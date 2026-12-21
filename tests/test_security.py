from uuid import UUID

import pytest
import jwt

from app.core.config import get_settings
from app.core.security import create_access_token, decode_access_token, hash_password, verify_password


def test_password_hashing_and_utf8_byte_limit(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://unused:unused@localhost/unused")
    monkeypatch.setenv("BCRYPT_ROUNDS", "4")
    get_settings.cache_clear()
    try:
        hashed = hash_password("correct horse")
        assert hashed != "correct horse"
        assert verify_password("correct horse", hashed)
        assert not verify_password("incorrect", hashed)
        with pytest.raises(ValueError):
            hash_password("é" * 37)
    finally:
        get_settings.cache_clear()


def test_jwt_requires_secret_and_rejects_tampering(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://unused:unused@localhost/unused")
    monkeypatch.setenv("JWT_SECRET", "x" * 32)
    get_settings.cache_clear()
    try:
        token = create_access_token(UUID("12345678-1234-4234-8234-123456789abc"), 4, "csrf-test", "super-admin", UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"))
        claims = decode_access_token(token)
        assert claims["sub"] == "12345678-1234-4234-8234-123456789abc"
        assert claims["id"] == "12345678-1234-4234-8234-123456789abc"
        assert claims["role"] == "super-admin"
        forged = jwt.encode({"sub": "123", "ver": 4}, "y" * 32, algorithm="HS256")
        with pytest.raises(jwt.InvalidTokenError):
            decode_access_token(forged)
    finally:
        get_settings.cache_clear()


def test_daily_cutoff_in_india_time():
    from datetime import UTC, datetime
    from app.core.security import next_session_cutoff, session_cutoff
    before = datetime(2026, 12, 17, 23, 29, 59, tzinfo=UTC)  # 04:59:59 IST
    at = datetime(2026, 12, 17, 23, 30, tzinfo=UTC)  # 05:00 IST
    assert session_cutoff(before) == datetime(2026, 12, 16, 23, 30, tzinfo=UTC)
    assert next_session_cutoff(before) == at
    assert session_cutoff(at) == at
    assert next_session_cutoff(at) == datetime(2026, 12, 18, 23, 30, tzinfo=UTC)
