"""Application configuration loaded from environment variables."""

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Compute repository root from this file location once at import time.
_REPO_ROOT = Path(__file__).resolve().parent.parent
_DEFAULT_DATABASE_PATH = (_REPO_ROOT / "data" / "demo.sqlite3").resolve()


class Settings(BaseSettings):
    """Runtime settings for the API and Groq client.

    Environment variables follow the names in ``.env.example``.
    """

    model_config = SettingsConfigDict(
        # Load environment variables from .env if present.
        env_file=".env",
        # Explicit UTF-8 parsing for predictable behavior across platforms.
        env_file_encoding="utf-8",
        # Ignore unknown env variables so startup remains flexible.
        extra="ignore",
    )

    groq_api_key: str = Field(min_length=1)
    groq_model: str = "llama-3.3-70b-versatile"
    database_path: str = str(_DEFAULT_DATABASE_PATH)
    # Number of retries after the first attempt (total attempts = sql_max_retries + 1).
    sql_max_retries: int = Field(default=3, ge=0, le=10)

    def resolved_database_path(self) -> Path:
        """Return the absolute SQLite database path used by the app."""
        return Path(self.database_path).expanduser().resolve()


def repo_root() -> Path:
    """Absolute path to the repository root (directory containing ``app/``)."""
    return _REPO_ROOT
