"""Validated settings for the local, unauthenticated backend."""

from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

DEFAULT_CONTENT_DIR = Path(__file__).resolve().parents[2] / "content"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",  # Compose also reads POSTGRES_* from the same .env.
        hide_input_in_errors=True,
    )

    app_env: Literal["development", "test"] = "development"
    api_host: Literal["127.0.0.1", "::1"] = "127.0.0.1"
    api_port: int = Field(default=8000, ge=1, le=65535)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    content_dir: Path = DEFAULT_CONTENT_DIR
    cors_allowed_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:3000", "http://127.0.0.1:3000"]
    )
    database_url: SecretStr = SecretStr(
        "postgresql+asyncpg://interview@127.0.0.1:5432/interview_hub"
    )

    @field_validator("content_dir", mode="before")
    @classmethod
    def nonblank_content_directory(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            raise ValueError("CONTENT_DIR must not be blank")
        return value

    @field_validator("cors_allowed_origins", mode="before")
    @classmethod
    def split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",")] if value.strip() else []
        return value

    @field_validator("cors_allowed_origins")
    @classmethod
    def validate_origins(cls, origins: list[str]) -> list[str]:
        for origin in origins:
            parsed = urlsplit(origin)
            if (
                parsed.scheme not in {"http", "https"}
                or not parsed.hostname
                or parsed.username is not None
                or parsed.password is not None
                or parsed.path
                or "?" in origin
                or "#" in origin
                or "*" in origin
                or any(character.isspace() for character in origin)
                or parsed.port == 0
            ):
                raise ValueError("CORS origins must be exact HTTP(S) origins without paths")
        return origins

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: SecretStr) -> SecretStr:
        parsed = urlsplit(value.get_secret_value())
        if (
            parsed.scheme != "postgresql+asyncpg"
            or not parsed.hostname
            or not parsed.path.strip("/")
            or parsed.port == 0
        ):
            raise ValueError("DATABASE_URL must name a PostgreSQL database using asyncpg")
        return value
