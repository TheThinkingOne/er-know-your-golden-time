from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
)

from pydantic import BaseModel

from app.core.config import settings

from app.core.security import (
    authenticate_admin,
    create_admin_access_token,
    get_current_admin,
)


router = APIRouter(
    prefix="/admin",
    tags=["Admin"]
)


class AdminLoginRequest(BaseModel):
    username: str
    password: str


class AdminLoginResponse(BaseModel):
    accessToken: str
    tokenType: str
    expiresIn: int


@router.post(
    "/login",
    response_model=AdminLoginResponse
)
async def admin_login(
    request: AdminLoginRequest
):

    authenticated = authenticate_admin(
        username=request.username,
        password=request.password
    )

    if not authenticated:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=(
                "관리자 아이디 또는 "
                "비밀번호가 올바르지 않습니다."
            )
        )

    access_token = (
        create_admin_access_token()
    )

    return {
        "accessToken": access_token,
        "tokenType": "bearer",
        "expiresIn":
            settings.ADMIN_TOKEN_EXPIRE_MINUTES
            * 60,
    }


@router.get("/me")
async def get_admin_me(
    admin: dict = Depends(
        get_current_admin
    )
):

    return {
        "authenticated": True,
        "admin": admin,
    }