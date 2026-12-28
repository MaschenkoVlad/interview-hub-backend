"""Content startup and HTTP reads must not fetch URLs or run displayed examples."""

import os
import socket
import subprocess
import urllib.request
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def test_published_examples_and_source_links_are_inert(
    public_catalog: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    card = next((public_catalog / "questions").rglob("js-promises-001.md"))
    sentinel = tmp_path / "executed"
    examples = (
        "\n\n```python\nfrom pathlib import Path\n"
        f"Path({str(sentinel)!r}).touch()\n```\n"
        "\n```javascript\nfetch('http://127.0.0.1:9/private');\n```\n"
        "\n[Source](http://127.0.0.1:9/private)\n"
        "\n[Unreachable source](https://unreachable.invalid/reference)\n"
    )
    card.write_text(card.read_text(encoding="utf-8") + examples, encoding="utf-8")

    def forbidden(*args: object, **kwargs: object) -> None:
        pytest.fail("Content processing attempted network access or subprocess execution")

    monkeypatch.setattr(socket.socket, "connect", forbidden)
    monkeypatch.setattr(socket, "create_connection", forbidden)
    monkeypatch.setattr(urllib.request, "urlopen", forbidden)
    monkeypatch.setattr(subprocess, "Popen", forbidden)
    monkeypatch.setattr(os, "system", forbidden)
    with TestClient(create_app(Settings(content_dir=public_catalog))) as client:
        response = client.get("/api/v1/questions/js-promises-001")
        assert response.status_code == 200
        answer = "".join(value or "" for value in response.json()["answer"].values())
        assert examples in answer
        assert client.get("/api/v1/questions").json()["total"] == 3
    assert not sentinel.exists()
