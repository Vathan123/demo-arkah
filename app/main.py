from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import get_settings
from app.core.cors import NGROK_ORIGIN_REGEX
from app.core.exceptions import register_exception_handlers


def create_app() -> FastAPI:
    app = FastAPI(title=get_settings().app_name)
    settings = get_settings()
    if settings.allowed_origins or settings.allow_ngrok_origins:
        app.add_middleware(CORSMiddleware, allow_origins=settings.allowed_origins,
                           allow_origin_regex=NGROK_ORIGIN_REGEX if settings.allow_ngrok_origins else None,
                           allow_credentials=True, allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
                           allow_headers=["Content-Type", "X-CSRF-Token", "ngrok-skip-browser-warning"])
    register_exception_handlers(app)
    app.include_router(api_router)
    return app


app = create_app()
