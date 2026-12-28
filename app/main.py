"""Application factory, validating configuration before accepting requests."""

from fastapi import FastAPI

from app.composition import build_app
from app.core.config import Settings


def create_app(settings: Settings | None = None) -> FastAPI:
    return build_app(settings if settings is not None else Settings())
