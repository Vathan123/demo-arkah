"""Authentication and database-backed, multi-process login throttling."""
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
from app.core.cors import is_allowed_origin
from app.core.security import create_access_token, next_session_cutoff, verify_password
from app.models.access import LoginEvent, LoginLimit, RefreshSession, User
from app.models.company import Company
from app.models.permission import Permission
from app.schemas.access import LoginRead, LoginUserRead
from app.services.access_service import accessible_companies, is_super_admin, user_read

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


def login(db: Session, request: Request, response: Response, user_id: str, password: str) -> LoginRead | JSONResponse:
    settings = get_settings()
    origin = request.headers.get("origin")
    if origin and not is_allowed_origin(origin, settings):
        raise HTTPException(403, "Origin not allowed")
    now = datetime.now(UTC)
    window = timedelta(minutes=settings.login_window_minutes)
    account_key = _key("account", user_id)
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
    user = db.scalar(select(User).where(User.user_id == user_id))
    valid = verify_password(password, user.password_hash if user else DUMMY_HASH.decode())
    if not user or not valid or user.status != "active" or user.role.status != "active":
        account.count += 1
        if account.count >= settings.login_account_failures:
            account.blocked_until = now + window
        db.commit()
        raise HTTPException(401, "Invalid credentials")
    account.count, account.window_start, account.blocked_until = 0, now, None
    csrf = secrets.token_urlsafe(32)
    companies = list(db.scalars(accessible_companies(user).order_by(Company.company_name, Company.id)))
    result = user_read(user, companies)
    refresh_token = secrets.token_urlsafe(48)
    cutoff = next_session_cutoff(now)
    session = RefreshSession(user_id=user.id, token_hash=_token_hash(refresh_token),
                             csrf_hash=_token_hash(csrf), token_version=user.token_version,
                             expires_at=cutoff)
    db.add(session)
    db.flush()
    token = create_access_token(user.id, user.token_version, csrf, user.role.role_name, session.id)
    db.add(LoginEvent(user_id=user.id))
    db.commit()
    _set_session_cookies(response, token, refresh_token, csrf, cutoff)
    effective = (list(db.scalars(select(Permission).where(Permission.status == "active")))
                 if is_super_admin(user) else [p for p in user.permissions if p.status == "active"])
    permission_codes = sorted({p.code for p in effective})
    company_name = result.companies[0].company_name if result.companies else None
    return LoginRead(
        user=LoginUserRead(**result.model_dump(exclude={"permissions"}), company_name=company_name),
        permissions=permission_codes,
    )


def _token_hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _set_session_cookies(response: Response, access: str, refresh: str, csrf: str,
                         refresh_expires: datetime) -> None:
    settings = get_settings()
    seconds = max(0, int((refresh_expires - datetime.now(UTC)).total_seconds()))
    common = {"secure": settings.cookie_secure, "samesite": settings.cookie_samesite, "path": "/"}
    response.set_cookie("lt_access", access, httponly=True,
                        max_age=min(settings.token_expire_minutes * 60, seconds), **common)
    response.set_cookie("lt_refresh", refresh, httponly=True, max_age=seconds, **common)
    response.set_cookie("lt_csrf", csrf, httponly=False, max_age=seconds, **common)
    response.headers["Cache-Control"] = "no-store"


def refresh_session(db: Session, request: Request, response: Response) -> None:
    settings = get_settings()
    origin = request.headers.get("origin")
    if origin and not is_allowed_origin(origin, settings):
        raise HTTPException(403, "Origin not allowed")
    refresh = request.cookies.get("lt_refresh", "")
    csrf = request.cookies.get("lt_csrf", "")
    header = request.headers.get("X-CSRF-Token", "")
    if not refresh:
        raise HTTPException(401, "Authentication required")
    if not csrf or not header or not hmac.compare_digest(csrf, header):
        raise HTTPException(403, "Invalid CSRF token")
    session = db.scalar(select(RefreshSession).where(
        RefreshSession.token_hash == _token_hash(refresh)).with_for_update())
    now = datetime.now(UTC)
    if not session or session.expires_at <= now:
        raise HTTPException(401, "Authentication required")
    if not hmac.compare_digest(session.csrf_hash, _token_hash(csrf)):
        raise HTTPException(403, "Invalid CSRF token")
    user = db.get(User, session.user_id)
    if (not user or user.status != "active"
            or user.role.status != "active" or user.token_version != session.token_version):
        raise HTTPException(401, "Authentication required")
    new_refresh, new_csrf = secrets.token_urlsafe(48), secrets.token_urlsafe(32)
    access = create_access_token(user.id, user.token_version, new_csrf, user.role.role_name, session.id)
    session.token_hash = _token_hash(new_refresh)
    session.csrf_hash = _token_hash(new_csrf)
    expiry = session.expires_at
    db.commit()
    _set_session_cookies(response, access, new_refresh, new_csrf, expiry)


def logout_session(db: Session, request: Request, response: Response) -> None:
    """Revoke the current refresh session and clear its cookies."""
    settings = get_settings()
    origin = request.headers.get("origin")
    if origin and not is_allowed_origin(origin, settings):
        raise HTTPException(403, "Origin not allowed")
    refresh = request.cookies.get("lt_refresh", "")
    csrf = request.cookies.get("lt_csrf", "")
    header = request.headers.get("X-CSRF-Token", "")
    if not refresh:
        raise HTTPException(401, "Authentication required")
    if not csrf or not header or not hmac.compare_digest(csrf, header):
        raise HTTPException(403, "Invalid CSRF token")
    session = db.scalar(select(RefreshSession).where(
        RefreshSession.token_hash == _token_hash(refresh)).with_for_update())
    if session is None or session.expires_at <= datetime.now(UTC):
        raise HTTPException(401, "Authentication required")
    if not hmac.compare_digest(session.csrf_hash, _token_hash(csrf)):
        raise HTTPException(403, "Invalid CSRF token")
    db.delete(session)
    db.commit()
    common = {"path": "/", "secure": settings.cookie_secure, "samesite": settings.cookie_samesite}
    response.delete_cookie("lt_access", httponly=True, **common)
    response.delete_cookie("lt_refresh", httponly=True, **common)
    response.delete_cookie("lt_csrf", httponly=False, **common)
    response.headers["Cache-Control"] = "no-store"
