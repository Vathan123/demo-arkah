
from fastapi import APIRouter, HTTPException, Request, Response

from app.api.auth_dependencies import CurrentUser
from app.api.dependencies import DbSession
from app.core.security import verify_password
from app.schemas.access import (LoginRequest, PasswordChange)
from app.services import access_service as service
from app.services.auth_service import login
from app.shared.responses import ApiResponse

router = APIRouter()


@router.post("/auth/login")
def login_endpoint(payload: LoginRequest, request: Request, response: Response, db: DbSession):
    result = login(db, request, response, payload.company_id, payload.user_id, payload.password)
    from fastapi.responses import JSONResponse
    if isinstance(result, JSONResponse):
        return result
    return ApiResponse[dict](message="Login successful", data=result)


@router.post("/auth/change-password")
def change_password(payload: PasswordChange, user: CurrentUser, db: DbSession):
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(400, "Current password is incorrect")
    service.set_password(user, payload.new_password)
    user.token_version += 1
    service.commit(db)
    return ApiResponse[None](message="Password changed; please sign in again")

