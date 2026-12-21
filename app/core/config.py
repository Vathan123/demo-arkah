from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Arakh API"
    database_url: str
    jwt_secret: str = ""
    system_token: str = ""
    token_expire_minutes: int = 60
    cookie_secure: bool = True
    cookie_samesite: str = "lax"
    allowed_origins: list[str] = []
    allow_ngrok_origins: bool = True
    supabase_url: str = ""
    supabase_secret_key: str = ""
    supabase_bucket: str = ""
    gemini_api_key: str = ""
    gemini_model: str = ""
    bcrypt_rounds: int = 12
    login_window_minutes: int = 15
    login_account_failures: int = 5
    login_ip_requests: int = 100


@lru_cache
def get_settings() -> Settings:
    return Settings()
