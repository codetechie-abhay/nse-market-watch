from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)


class Settings(BaseSettings):
    upstox_access_token: str = ""
    upstox_api_key: str = ""
    upstox_api_secret: str = ""
    upstox_redirect_uri: str = "http://localhost:8000/api/auth/upstox/callback"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    cache_ttl_seconds: int = 30
    historical_refresh_concurrency: int = 8

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()

# In-memory runtime override so users can paste/update their Upstox daily token from the UI
_runtime_token: str = settings.upstox_access_token.strip()


def get_active_token(header_token: str | None = None) -> str:
    if header_token and header_token.strip():
        return header_token.strip()
    return _runtime_token


def set_runtime_token(token: str) -> None:
    global _runtime_token
    _runtime_token = token.strip()
