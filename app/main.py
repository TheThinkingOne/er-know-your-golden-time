from fastapi import FastAPI

from app.routers.analysis import router as analysis_router

from app.routers.admin import (
    router as admin_router
)

from fastapi.middleware.cors import CORSMiddleware



app = FastAPI(
    title="ER Know Your Golden Time API",
    description="이터널 리턴 랭크 전적 시간대 분석 API",
    version="0.1.0"
)

## MIDDLE WARE
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(analysis_router)

# 관리자계정 라우터
app.include_router(admin_router)


@app.get("/")
def root():
    return {
        "message": "ER Know Your Golden Time"
    }