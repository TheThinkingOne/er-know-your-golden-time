from pathlib import PurePosixPath

from fastapi import (
    HTTPException,
    UploadFile,
    status,
)

from vercel import blob


# 관리자 이미지 최대 4MB
MAX_IMAGE_SIZE = 4 * 1024 * 1024


ALLOWED_CONTENT_TYPES = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/webp": ".webp",
}


ALLOWED_ASSET_ROOTS = {
    "characters",
    "craftitems",
    "equipitems_basicweapon",
    "equipitems_epic",
    "equipitems_epicweapon",
    "equipitems_legendary",
    "equipitems_legendaryweapon",
    "equipitems_mythic",
    "equipitems_mythicweapon",
    "weapongroup",
}


class AdminAssetService:

    def _build_blob_path(
        self,
        asset_path: str,
        extension: str
    ) -> str:
        """
        예:
        characters/19_blair/mini.png

        →

        assets/characters/19_blair/mini.png
        """

        normalized = (
            asset_path
            .strip()
            .replace("\\", "/")
            .lstrip("/")
        )

        path = PurePosixPath(normalized)

        if not path.parts:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="이미지 경로가 비어 있습니다."
            )

        if ".." in path.parts:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="잘못된 이미지 경로입니다."
            )

        root_folder = path.parts[0]

        if root_folder not in ALLOWED_ASSET_ROOTS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "허용되지 않은 이미지 분류입니다: "
                    f"{root_folder}"
                )
            )

        # 입력 확장자를 제거하고
        # 실제 MIME 타입의 확장자로 통일
        path_without_suffix = path.with_suffix("")

        return (
            f"assets/"
            f"{path_without_suffix}"
            f"{extension}"
        )

    async def upload_image(
        self,
        asset_path: str,
        file: UploadFile
    ) -> dict:

        content_type = file.content_type

        # -------------------------
        # 1. 파일 형식 확인
        # -------------------------

        if content_type not in ALLOWED_CONTENT_TYPES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "PNG, JPG, WEBP 이미지만 "
                    "업로드할 수 있습니다."
                )
            )

        # -------------------------
        # 2. 파일 읽기 / 크기 검사
        # -------------------------

        file_bytes = await file.read(
            MAX_IMAGE_SIZE + 1
        )

        if len(file_bytes) > MAX_IMAGE_SIZE:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=(
                    "이미지는 4MB 이하만 "
                    "업로드할 수 있습니다."
                )
            )

        if len(file_bytes) == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="빈 파일은 업로드할 수 없습니다."
            )

        extension = ALLOWED_CONTENT_TYPES[
            content_type
        ]

        # -------------------------
        # 3. Blob 저장 경로 생성
        # -------------------------

        blob_path = self._build_blob_path(
            asset_path=asset_path,
            extension=extension
        )

        # -------------------------
        # 4. Vercel Blob 업로드
        # -------------------------

        try:

            uploaded = await blob.put_blob(
                blob_path,
                file_bytes,

                access="public",

                content_type=content_type,

                # 동일 pathname이면 교체 허용
                allow_overwrite=True,

                # 이미지 교체 후 캐시가 너무 오래 남지 않도록
                cache_control_max_age=60,
            )

        except Exception as e:

            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=(
                    "Vercel Blob 이미지 업로드에 "
                    f"실패했습니다: {str(e)}"
                )
            )

        # -------------------------
        # 5. 업로드 결과 반환
        # -------------------------

        return {
            "assetPath": blob_path,

            "url": uploaded.url,

            "downloadUrl":
                uploaded.download_url,

            "pathname":
                uploaded.pathname,

            "contentType":
                uploaded.content_type,

            "sizeBytes":
                len(file_bytes),
        }


admin_asset_service = AdminAssetService()