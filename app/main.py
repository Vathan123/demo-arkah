from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers


def create_app() -> FastAPI:
    app = FastAPI(title=get_settings().app_name)
    settings = get_settings()
    if settings.allowed_origins:
        app.add_middleware(CORSMiddleware, allow_origins=settings.allowed_origins,
                           allow_credentials=True, allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
                           allow_headers=["Content-Type", "X-CSRF-Token"])
    register_exception_handlers(app)
    app.include_router(api_router)
    return app


app = create_app()
