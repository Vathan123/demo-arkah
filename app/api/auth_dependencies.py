from uuid import UUID

import hmac
from datetime import UTC, datetime
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Request
from sqlalchemy import select

from app.api.dependencies import DbSession
from app.core.security import decode_access_token, session_cutoff
from app.models.access import User


def get_current_user(request: Request, db: DbSession) -> User:
    token = request.cookies.get("access_token")
    try:
        if not token:
            raise ValueError("Missing cookie")
        claims = decode_access_token(token)
        if int(claims["iat"]) < int(session_cutoff(datetime.now(UTC)).timestamp()):
            raise ValueError("Session has expired at the daily cutoff")
        user_id = UUID(claims["sub"])
        user = db.scalar(select(User).where(User.id == user_id))
        if (user is None or user.status != "active" or user.role.status != "active" or user.company.status != "active"
                or claims.get("ver") != user.token_version):
            raise ValueError("Inactive session")
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            csrf = request.headers.get("X-CSRF-Token", "")
            expected = claims.get("csrf", "")
            if not expected or not hmac.compare_digest(csrf, expected):
                raise HTTPException(status_code=403, detail="Invalid CSRF token")
        return user
    except (ValueError, TypeError, KeyError, jwt.InvalidTokenError):
        raise HTTPException(status_code=401, detail="Authentication required") from None


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_permission(code: str):
    def check(user: CurrentUser) -> User:
        if user.role.role_name == "super-admin":
            return user
        if any(p.code == code and p.status == "active" for p in user.permissions):
            return user
        raise HTTPException(status_code=403, detail="Permission denied")
    return check
