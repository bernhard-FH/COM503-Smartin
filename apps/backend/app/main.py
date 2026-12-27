from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.chat import router as chat_router
from app.api.health import router
from app.api.oebb import router as oebb_router
from app.api.transcription import router as transcription_router
from app.api.transit import router as transit_router
from app.config import get_settings


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="Smartin API", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )
    app.include_router(router, prefix="/api/v1")
    app.include_router(transit_router, prefix="/api/v1")
    app.include_router(oebb_router, prefix="/api/v1")
    app.include_router(chat_router, prefix="/api/v1")
    app.include_router(transcription_router, prefix="/api/v1")
    return app


app = create_app()
