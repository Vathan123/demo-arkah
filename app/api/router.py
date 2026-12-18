from fastapi import APIRouter

from app.api.v1 import auth, health, logins, roles, system, users

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router, tags=["Health"])
api_router.include_router(auth.router, tags=["Authentication"])
api_router.include_router(system.router, tags=["System jobs"])
api_router.include_router(roles.router, tags=["Roles"])
api_router.include_router(users.router, tags=["Users"])
api_router.include_router(logins.router, tags=["Login history"])
