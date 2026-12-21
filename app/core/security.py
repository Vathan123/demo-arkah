"""Password and token primitives. Never log password or token values."""
from uuid import UUID


from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

import bcrypt
import jwt

from app.core.config import get_settings


def hash_password(password: str) -> str:
    raw = password.encode("utf-8")
    if not raw or len(raw) > 72:
        raise ValueError("Password must be between 1 and 72 UTF-8 bytes")
    return bcrypt.hashpw(raw, bcrypt.gensalt(rounds=get_settings().bcrypt_rounds)).decode("ascii")


def verify_password(password: str, password_hash: str) -> bool:
    raw = password.encode("utf-8")
    if not raw or len(raw) > 72:
        return False
    try:
        return bcrypt.checkpw(raw, password_hash.encode("ascii"))
    except (ValueError, UnicodeError):
        return False


INDIA_TIME = ZoneInfo("Asia/Kolkata")


def session_cutoff(now: datetime) -> datetime:
    """Return the most recent 05:00 India-time session boundary in UTC."""
    if now.tzinfo is None:
        raise ValueError("An aware datetime is required")
    local = now.astimezone(INDIA_TIME)
    boundary = datetime.combine(local.date(), time(5), tzinfo=INDIA_TIME)
    if local < boundary:
        boundary -= timedelta(days=1)
    return boundary.astimezone(UTC)


def next_session_cutoff(now: datetime) -> datetime:
    return session_cutoff(now) + timedelta(days=1)


def create_access_token(user_id: UUID, token_version: int, csrf: str, role: str, session_id: UUID) -> str:
    settings = get_settings()
    if len(settings.jwt_secret.encode("utf-8")) < 32:
        raise ValueError("JWT_SECRET must contain at least 32 bytes")
    now = datetime.now(UTC)
    return jwt.encode(
        {"sub": str(user_id), "id": str(user_id), "role": role, "sid": str(session_id),
         "ver": token_version, "csrf": csrf, "iat": now,
         "exp": min(now + timedelta(minutes=settings.token_expire_minutes), next_session_cutoff(now))},
        settings.jwt_secret, algorithm="HS256",
    )


def decode_access_token(token: str) -> dict:
    settings = get_settings()
    if len(settings.jwt_secret.encode("utf-8")) < 32:
        raise ValueError("JWT_SECRET must contain at least 32 bytes")
    return jwt.decode(token, settings.jwt_secret, algorithms=["HS256"],
                      options={"require": ["sub", "ver", "iat", "exp"]})
