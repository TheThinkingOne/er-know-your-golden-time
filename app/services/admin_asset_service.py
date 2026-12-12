from pathlib import PurePosixPath

from fastapi import (
    HTTPException,
    UploadFile,
    status,
)

from vercel.blob import AsyncBlobClient


# Vercel Function의 server upload 제한이 4.5MB이므로
# 우리 관리자 이미지는 4MB 이하로 제한
MAX_IMAGE_SIZE = 4 * 1024 * 1024


ALLOWED_CONTENT_TYPES = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/webp": ".webp",
}


# 현재 우리 프로젝트 assets 폴더 구조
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

    async def upload_image(
        self,
        asset_path: str,
        file: UploadFile
    ) -> dict:

        content_type = file.content_type

        if content_type not in ALLOWED_CONTENT_TYPES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="PNG, JPG, WEBP 이미지만 업로드할 수 있습니다."
            )

        file_bytes = await file.read(
            MAX_IMAGE_SIZE + 1
        )

        if len(file_bytes) > MAX_IMAGE_SIZE:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="이미지는 4MB 이하만 업로드할 수 있습니다."
            )

        if len(file_bytes) == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="빈 파일은 업로드할 수 없습니다."
            )

        extension = ALLOWED_CONTENT_TYPES[
            content_type
        ]

        blob_path = self._build_blob_path(
            asset_path=asset_path,
            extension=extension
        )

        try:
            # 실제 업로드할 때만 Blob Client 생성
            blob_client = AsyncBlobClient()

            blob = await blob_client.put(
                blob_path,
                file_bytes,
                access="public",
                content_type=content_type,
                overwrite=True,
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

        return {
            "assetPath": blob_path,
            "url": blob.url,
            "downloadUrl": blob.download_url,
            "contentType": blob.content_type,
            "pathname": blob.pathname,
        }


    def _build_blob_path(
        self,
        asset_path: str,
        extension: str
    ) -> str:
        """
        관리자에게 전달받은 이미지 경로를 검증하고
        Blob 저장 경로로 변환합니다.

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

        # ../ 등을 이용한 이상한 경로 차단
        if ".." in path.parts:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="잘못된 이미지 경로입니다."
            )

        if not path.parts:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="이미지 경로가 비어 있습니다."
            )

        root_folder = path.parts[0]

        if root_folder not in ALLOWED_ASSET_ROOTS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"허용되지 않은 이미지 분류입니다: "
                    f"{root_folder}"
                )
            )

        # 실제 업로드된 MIME에 맞춰 확장자를 통일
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

        if content_type not in ALLOWED_CONTENT_TYPES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "PNG, JPG, WEBP 이미지만 "
                    "업로드할 수 있습니다."
                )
            )

        # MAX + 1까지 읽어서 초과 여부 검사
        file_bytes = await file.read(
            MAX_IMAGE_SIZE + 1
        )

        if len(file_bytes) > MAX_IMAGE_SIZE:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="이미지는 4MB 이하만 업로드할 수 있습니다."
            )

        if len(file_bytes) == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="빈 파일은 업로드할 수 없습니다."
            )

        extension = ALLOWED_CONTENT_TYPES[
            content_type
        ]

        blob_path = self._build_blob_path(
            asset_path=asset_path,
            extension=extension
        )

        try:

            blob = await self.blob_client.put(
                blob_path,
                file_bytes,

                access="public",

                content_type=content_type,

                # 같은 asset path 업로드 시 교체
                overwrite=True,

                # 관리자 교체 이미지가
                # 너무 오래 캐싱되지 않도록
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

        return {
            "assetPath": blob_path,
            "url": blob.url,
            "downloadUrl": blob.download_url,
            "contentType": blob.content_type,
            "pathname": blob.pathname,
        }


admin_asset_service = AdminAssetService()