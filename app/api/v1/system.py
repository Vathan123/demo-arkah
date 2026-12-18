"""System-only scheduler endpoint for the daily session boundary."""
import hmac
from datetime import UTC, datetime

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel

from app.core.config import get_settings
from app.core.security import session_cutoff
from app.shared.responses import ApiResponse

router = APIRouter()


class SessionExpiryResult(BaseModel):
    cutoff_at: datetime
    timezone: str = "Asia/Kolkata"


@router.post("/system/expire-access-tokens", response_model=ApiResponse[SessionExpiryResult])
def expire_access_tokens(authorization: str | None = Header(default=None)):
    secret = get_settings().system_token
    if len(secret.encode("utf-8")) < 32:
        raise HTTPException(503, "System token is not configured")
    expected = f"Bearer {secret}"
    if not authorization or not hmac.compare_digest(authorization.encode(), expected.encode()):
        raise HTTPException(401, "Invalid system token")
    cutoff = session_cutoff(datetime.now(UTC))
    return ApiResponse[SessionExpiryResult](
        message="Daily session cutoff enforced", data=SessionExpiryResult(cutoff_at=cutoff)
    )
