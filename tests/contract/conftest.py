"""HTTP catalog fixtures publish only isolated copies of the review pilot."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


@pytest.fixture
def catalog_client(public_catalog: Path) -> Iterator[TestClient]:
    with TestClient(create_app(Settings(content_dir=public_catalog))) as client:
        yield client
