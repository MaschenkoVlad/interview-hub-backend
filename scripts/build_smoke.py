"""Compile a staged runtime and check the supported launcher over local HTTP.

Uses only temporary files and an ephemeral loopback port. No database, migrations,
frontend, .env, source URLs or operator configuration are used.
"""

import compileall
import http.client
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def get_json(port: int, path: str) -> object:
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=1)
    try:
        connection.request("GET", path)
        response = connection.getresponse()
        if response.status != 200 or not response.getheader("X-Request-ID"):
            raise RuntimeError("Unexpected HTTP response during build smoke")
        return json.loads(response.read())
    finally:
        connection.close()


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="interview-hub-build-") as temporary:
        stage = Path(temporary)
        for directory in ("app", "content"):
            shutil.copytree(
                ROOT / directory, stage / directory, ignore=shutil.ignore_patterns("__pycache__")
            )
        if not compileall.compile_dir(stage / "app", quiet=2):
            raise RuntimeError("Runtime compilation failed")
        # Release the selected port immediately before starting the supported launcher.
        # Any intervening port collision causes a failed smoke, never a public bind.
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        environment = {
            "PATH": os.defpath,
            "PYTHONPATH": str(stage),
            "PYTHONIOENCODING": "utf-8",
            "APP_ENV": "test",
            "API_HOST": "127.0.0.1",
            "API_PORT": str(port),
            "DATABASE_URL": "postgresql+asyncpg://unused@127.0.0.1:1/unused",
            "CORS_ALLOWED_ORIGINS": "",
        }
        with tempfile.TemporaryFile() as log:
            process = subprocess.Popen(
                [sys.executable, "-m", "app"],
                cwd=stage,
                env=environment,
                stdout=log,
                stderr=log,
            )
            try:
                deadline = time.monotonic() + 20
                while True:
                    if process.poll() is not None:
                        raise RuntimeError("Staged backend exited before becoming healthy")
                    try:
                        health = get_json(port, "/healthz")
                        break
                    except (OSError, http.client.HTTPException):
                        if time.monotonic() >= deadline:
                            raise RuntimeError("Staged backend startup timed out") from None
                        time.sleep(0.1)
                if health != {"status": "ok"}:
                    raise RuntimeError("Unexpected health response")
                page = get_json(port, "/api/v1/questions?limit=1")
                if not isinstance(page, dict) or page["limit"] != 1 or len(page["items"]) > 1:
                    raise RuntimeError("Unexpected catalog response")
                # Compare the actual running service with the versioned contract.
                schema = get_json(port, "/openapi.json")
                if not isinstance(schema, dict):
                    raise RuntimeError("Unexpected OpenAPI response")
                pinned = ROOT / "docs/openapi" / f"v{schema['info']['version']}.json"
                if schema != json.loads(pinned.read_text(encoding="utf-8")):
                    raise RuntimeError("Staged backend OpenAPI differs from the pinned contract")
            finally:
                if process.poll() is None:
                    process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)
        print("Build smoke passed: staged compilation, launcher, health, catalog and OpenAPI.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError) as error:
        print(f"Build smoke failed: {error}", file=sys.stderr)
        raise SystemExit(1) from None
