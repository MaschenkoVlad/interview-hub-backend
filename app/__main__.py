"""Run with `uv run python -m app` to honor validated API_HOST/API_PORT."""

import logging

import uvicorn
from pydantic import ValidationError
from pydantic_settings import SettingsError

from app.core.config import Settings
from app.core.logging import configure_logging
from app.main import create_app


def main() -> None:
    configure_logging("INFO")
    try:
        settings = Settings()
    except (ValidationError, SettingsError):
        logging.getLogger("interview_hub").error(
            "configuration_invalid", extra={"error_code": "configuration_invalid"}
        )
        raise SystemExit(2) from None
    configure_logging(settings.log_level)
    uvicorn.run(
        create_app(settings),
        host=settings.api_host,
        port=settings.api_port,
        log_level=settings.log_level.lower(),
        access_log=False,  # Our completion log omits raw paths and query strings.
        proxy_headers=False,
    )


if __name__ == "__main__":
    main()
