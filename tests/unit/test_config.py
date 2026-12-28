from pathlib import Path

import pytest
from pydantic import ValidationError

from app.core.config import DEFAULT_CONTENT_DIR, Settings
from app.main import create_app


def test_local_defaults() -> None:
    settings = Settings()
    assert settings.api_host == "127.0.0.1"
    assert settings.api_port == 8000
    assert settings.content_dir == DEFAULT_CONTENT_DIR
    assert settings.content_dir.is_absolute()
    assert settings.cors_allowed_origins == [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]


def test_dotenv_and_environment_precedence(monkeypatch: pytest.MonkeyPatch) -> None:
    Path(".env").write_text(
        "API_PORT=8123\n"
        "POSTGRES_PASSWORD=example_only\n"
        "DATABASE_URL=postgresql+asyncpg://interview:${POSTGRES_PASSWORD}@127.0.0.1/db\n"
        "CORS_ALLOWED_ORIGINS=http://localhost:3100, http://127.0.0.1:3100\n",
        encoding="utf-8",
    )
    settings = Settings()
    assert settings.api_port == 8123
    assert settings.cors_allowed_origins == [
        "http://localhost:3100",
        "http://127.0.0.1:3100",
    ]
    assert ":example_only@" in settings.database_url.get_secret_value()
    monkeypatch.setenv("API_PORT", "8124")
    assert Settings().api_port == 8124


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("API_PORT", "0"),
        ("API_PORT", "65536"),
        ("API_PORT", "not-a-port"),
        ("API_HOST", "0.0.0.0"),
        ("API_HOST", "192.168.1.2"),
        ("APP_ENV", "production"),
        ("LOG_LEVEL", "verbose"),
        ("CONTENT_DIR", ""),
        ("CONTENT_DIR", " "),
        ("DATABASE_URL", "sqlite:///local.db"),
        ("DATABASE_URL", "postgresql+asyncpg://127.0.0.1"),
        ("DATABASE_URL", "postgresql+asyncpg://127.0.0.1:99999/db"),
        ("CORS_ALLOWED_ORIGINS", "*"),
        ("CORS_ALLOWED_ORIGINS", "http://*.example.com"),
        ("CORS_ALLOWED_ORIGINS", "http://localhost:3000/"),
        ("CORS_ALLOWED_ORIGINS", "http://localhost:3000/path"),
        ("CORS_ALLOWED_ORIGINS", "http://user:password@localhost:3000"),
        ("CORS_ALLOWED_ORIGINS", "http://localhost:3000?query=secret"),
        ("CORS_ALLOWED_ORIGINS", "http://localhost:3000#fragment"),
        ("CORS_ALLOWED_ORIGINS", "http://localhost:3000,"),
        ("CORS_ALLOWED_ORIGINS", "http://local host:3000"),
        ("CORS_ALLOWED_ORIGINS", "file://localhost"),
        ("CORS_ALLOWED_ORIGINS", "http://localhost:70000"),
    ],
)
def test_invalid_configuration_fails_before_app_creation(
    monkeypatch: pytest.MonkeyPatch, name: str, value: str
) -> None:
    monkeypatch.setenv(name, value)
    with pytest.raises(ValidationError):
        create_app()


def test_empty_cors_list_disables_browser_access(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", "")
    assert Settings().cors_allowed_origins == []


def test_database_credentials_are_redacted(monkeypatch: pytest.MonkeyPatch) -> None:
    secret = "never-print-this-password"
    monkeypatch.setenv("DATABASE_URL", f"postgresql+asyncpg://user:{secret}@localhost/db")
    assert secret not in repr(Settings())
    monkeypatch.setenv("DATABASE_URL", f"sqlite://user:{secret}@localhost/db")
    with pytest.raises(ValidationError) as caught:
        Settings()
    assert secret not in str(caught.value)
