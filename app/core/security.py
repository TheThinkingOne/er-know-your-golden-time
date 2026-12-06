from datetime import datetime, timedelta, timezone
import secrets

import jwt
from jwt.exceptions import InvalidTokenError

from fastapi import (
    Depends,
    HTTPException,
    status,
)

from fastapi.security import (
    HTTPAuthorizationCredentials,
    HTTPBearer,
)

from pwdlib import PasswordHash

from app.core.config import settings


# Argon2 기반 비밀번호 해시 처리
password_hash = PasswordHash.recommended()

# Authorization: Bearer <JWT>
bearer_scheme = HTTPBearer(
    auto_error=False
)


def _check_admin_config():
    """
    관리자 인증 환경변수가 제대로 설정되어 있는지 확인합니다.
    """

    if not settings.ADMIN_PASSWORD_HASH:
        raise HTTPException(
            status_code=500,
            detail=(
                "ADMIN_PASSWORD_HASH가 "
                "설정되어 있지 않습니다."
            )
        )

    if not settings.ADMIN_JWT_SECRET:
        raise HTTPException(
            status_code=500,
            detail=(
                "ADMIN_JWT_SECRET이 "
                "설정되어 있지 않습니다."
            )
        )


def authenticate_admin(
    username: str,
    password: str
) -> bool:
    """
    관리자 아이디/비밀번호를 검사합니다.
    """

    _check_admin_config()

    # 일반 == 대신 constant-time 비교
    username_match = secrets.compare_digest(
        username,
        settings.ADMIN_USERNAME
    )

    if not username_match:
        return False

    try:
        return password_hash.verify(
            password,
            settings.ADMIN_PASSWORD_HASH
        )

    except Exception:
        return False


def create_admin_access_token() -> str:
    """
    관리자 로그인 성공 시 JWT를 생성합니다.
    """

    _check_admin_config()

    now = datetime.now(timezone.utc)

    expires_at = now + timedelta(
        minutes=settings.ADMIN_TOKEN_EXPIRE_MINUTES
    )

    payload = {
        "sub": (
            f"admin:{settings.ADMIN_USERNAME}"
        ),
        "role": "admin",
        "iat": now,
        "exp": expires_at,
    }

    token = jwt.encode(
        payload,
        settings.ADMIN_JWT_SECRET,
        algorithm="HS256"
    )

    return token


def get_current_admin(
    credentials: HTTPAuthorizationCredentials
    | None = Depends(bearer_scheme)
) -> dict:
    """
    관리자 전용 API에서 사용하는 인증 Dependency입니다.

    Spring의 Authentication / SecurityContext 검사와
    비슷한 역할입니다.
    """

    _check_admin_config()

    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="관리자 로그인이 필요합니다.",
            headers={
                "WWW-Authenticate": "Bearer"
            },
        )

    token = credentials.credentials

    try:

        payload = jwt.decode(
            token,
            settings.ADMIN_JWT_SECRET,
            algorithms=["HS256"]
        )

    except InvalidTokenError:

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=(
                "관리자 인증 토큰이 "
                "유효하지 않거나 만료되었습니다."
            ),
            headers={
                "WWW-Authenticate": "Bearer"
            },
        )

    expected_subject = (
        f"admin:{settings.ADMIN_USERNAME}"
    )

    if (
        payload.get("sub") != expected_subject
        or payload.get("role") != "admin"
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="관리자 권한이 없습니다."
        )

    return {
        "username": settings.ADMIN_USERNAME,
        "role": "admin",
    }