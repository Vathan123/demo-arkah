
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import JSONResponse

from app.api.auth_dependencies import CurrentUser
from app.api.dependencies import DbSession
from app.core.security import verify_password
from app.schemas.access import LoginRead, LoginRequest, PasswordChange
from app.services import access_service as service
from app.services.auth_service import login, logout_session, refresh_session
from app.shared.responses import ApiResponse

router = APIRouter()


@router.post("/auth/login", response_model=ApiResponse[LoginRead])
def login_endpoint(payload: LoginRequest, request: Request, response: Response, db: DbSession):
    result = login(db, request, response, payload.user_id, payload.password)
    if isinstance(result, JSONResponse):
        return result
    return ApiResponse[LoginRead](message="Login successful", data=result)


@router.post("/auth/refresh", response_model=ApiResponse[None])
def refresh_endpoint(request: Request, response: Response, db: DbSession):
    refresh_session(db, request, response)
    return ApiResponse[None](message="Session refreshed")


@router.post("/auth/logout", response_model=ApiResponse[None])
def logout_endpoint(request: Request, response: Response, db: DbSession):
    logout_session(db, request, response)
    return ApiResponse[None](message="Logged out successfully")


@router.post("/auth/change-password")
def change_password(payload: PasswordChange, user: CurrentUser, db: DbSession):
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(400, "Current password is incorrect")
    service.set_password(user, payload.new_password)
    user.token_version += 1
    service.commit(db)
    return ApiResponse[None](message="Password changed; please sign in again")

