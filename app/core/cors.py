"""Shared origin policy for CORS and the login origin check."""
import re

from app.core.config import Settings

# Only HTTPS origins on ngrok-managed subdomains; never match paths or lookalike hosts.
NGROK_ORIGIN_REGEX = (
    r"https://(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+"
    r"(?:ngrok-free\.(?:app|dev|pizza)|ngrok\.(?:app|dev|pizza|io))"
)


def is_allowed_origin(origin: str, settings: Settings) -> bool:
    return origin in settings.allowed_origins or (
        settings.allow_ngrok_origins and re.fullmatch(NGROK_ORIGIN_REGEX, origin) is not None
    )
