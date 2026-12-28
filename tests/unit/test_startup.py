import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

from app.__main__ import main

ROOT = Path(__file__).resolve().parents[2]


def test_launcher_honors_validated_address(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("API_HOST", "::1")
    monkeypatch.setenv("API_PORT", "8123")
    with patch("app.__main__.configure_logging"), patch("app.__main__.uvicorn.run") as run:
        main()
    assert run.call_args.kwargs["host"] == "::1"
    assert run.call_args.kwargs["port"] == 8123
    assert run.call_args.kwargs["access_log"] is False
    assert run.call_args.kwargs["proxy_headers"] is False


def test_invalid_startup_exits_without_exposing_values() -> None:
    secret = "invalid-sensitive-configuration"
    result = subprocess.run(
        [sys.executable, "-m", "app"],
        env={**os.environ, "PYTHONPATH": str(ROOT), "API_PORT": secret},
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    assert result.returncode == 2
    assert "configuration_invalid" in result.stderr
    assert secret not in result.stdout + result.stderr
    assert "Traceback" not in result.stderr
