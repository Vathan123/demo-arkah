"""Authentication and database-backed, multi-process login throttling."""
from uuid import UUID

import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import create_access_token, verify_password
from app.models.access import LoginEvent, LoginLimit, User
from app.models.permission import Permission

DUMMY_HASH = b"$2b$12$C6UzMDM.H6dfI/f/IKcEe.3uO4ZRVH3djRXtQjRoBg/Y4.XCtJGcW"


def _key(kind: str, value: str) -> str:
    secret = get_settings().jwt_secret
    if len(secret.encode()) < 32:
        raise HTTPException(503, "Authentication is not configured")
    return hmac.new(secret.encode(), f"{kind}:{value}".encode(), hashlib.sha256).hexdigest()


def _get_bucket(db: Session, key: str, now: datetime, window: timedelta) -> LoginLimit:
    db.execute(insert(LoginLimit).values(key=key, count=0, window_start=now)
               .on_conflict_do_nothing(index_elements=["key"]))
    bucket = db.scalar(select(LoginLimit).where(LoginLimit.key == key).with_for_update())
    if bucket.blocked_until and bucket.blocked_until <= now:
        bucket.count, bucket.window_start, bucket.blocked_until = 0, now, None
    elif not bucket.blocked_until and bucket.window_start + window <= now:
        bucket.count, bucket.window_start = 0, now
    return bucket


def _limited(seconds: int) -> JSONResponse:
    return JSONResponse(status_code=429, headers={"Retry-After": str(seconds)}, content={
        "success": False, "message": "Too many login attempts. Please try again later.",
        "data": None, "error": {"code": "RATE_LIMITED", "details": []},
        "meta": {"retry_after_seconds": seconds},
    })


def login(db: Session, request: Request, response: Response, company_id: UUID,
          user_id: str, password: str):
    from app.schemas.access import UserRead
    from app.services.access_service import user_read
    settings = get_settings()
    origin = request.headers.get("origin")
    if origin and origin not in settings.allowed_origins:
        raise HTTPException(403, "Origin not allowed")
    now = datetime.now(UTC)
    window = timedelta(minutes=settings.login_window_minutes)
    account_key = _key("account", f"{company_id}:{user_id}")
    ip_key = _key("ip", request.client.host if request.client else "unknown")
    # Acquire locks in deterministic order; all instances share the same counters.
    keys = sorted([account_key, ip_key])
    buckets = {key: _get_bucket(db, key, now, window) for key in keys}
    account, ip = buckets[account_key], buckets[ip_key]
    blocked = [b.blocked_until for b in (account, ip) if b.blocked_until and b.blocked_until > now]
    if blocked:
        seconds = max(1, int((max(blocked) - now).total_seconds()) + 1)
        db.commit()
        return _limited(seconds)
    ip.count += 1
    if ip.count > settings.login_ip_requests:
        ip.blocked_until = now + window
        db.commit()
        return _limited(int(window.total_seconds()))
    user = db.scalar(select(User).where(User.company_id == company_id, User.user_id == user_id))
    valid = verify_password(password, user.password_hash if user else DUMMY_HASH.decode())
    if not user or not valid or user.status != "active" or user.company.status != "active" or user.role.status != "active":
        account.count += 1
        if account.count >= settings.login_account_failures:
            account.blocked_until = now + window
        db.commit()
        raise HTTPException(401, "Invalid credentials")
    account.count, account.window_start, account.blocked_until = 0, now, None
    csrf = secrets.token_urlsafe(32)
    token = create_access_token(user.id, user.token_version, csrf, user.role.role_name)
    result: UserRead = user_read(user)
    db.add(LoginEvent(user_id=user.id, company_id=user.company_id))
    db.commit()
    response.set_cookie("access_token", token, httponly=True, secure=settings.cookie_secure,
                        samesite=settings.cookie_samesite, max_age=settings.token_expire_minutes * 60,
                        path="/")
    effective = (list(db.scalars(select(Permission).where(Permission.status == "active")))
                 if user.role.role_name == "super-admin" else [p for p in user.permissions if p.status == "active"])
    return {"user": result.model_dump(), "permissions": [
        {"id": p.id, "display_name": p.display_name, "code": p.code,
         "is_visible": p.is_visible, "status": p.status} for p in effective], "csrf_token": csrf}
