from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    UploadFile,
    status,
)

from app.services.admin_asset_service import (
    admin_asset_service,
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

## 파일 업로드 관련(경로, 이미지 형식 등)
@router.post("/assets/upload")
async def upload_admin_asset(
    asset_path: str = Form(...),
    file: UploadFile = File(...),

    admin: dict = Depends(
        get_current_admin
    ),
):

    result = await admin_asset_service.upload_image(
        asset_path=asset_path,
        file=file,
    )

    return {
        "message": "이미지 업로드가 완료되었습니다.",
        "uploadedBy": admin["username"],
        "asset": result,
    }