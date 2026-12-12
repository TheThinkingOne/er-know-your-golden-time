import os
from dotenv import load_dotenv

load_dotenv()

# Vercel 로컬 환경변수
load_dotenv(".env.local")

# 기존 프로젝트 환경변수
load_dotenv()

class Settings:

    # ER API
    ER_API_KEY: str = os.getenv("ER_API_KEY", "")
    ER_API_BASE_URL: str = "https://open-api.bser.io"

    # Admin Setting
    ADMIN_USERNAME: str = os.getenv("ADMIN_USERNAME","admin")

    ADMIN_PASSWORD_HASH: str = os.getenv(
        "ADMIN_PASSWORD_HASH",
        ""
    )

    ADMIN_JWT_SECRET: str = os.getenv(
        "ADMIN_JWT_SECRET",
        ""
    )

    ADMIN_TOKEN_EXPIRE_MINUTES: int = int(
        os.getenv(
            "ADMIN_TOKEN_EXPIRE_MINUTES",
            "60"
        )
    )


settings = Settings()