import os
import subprocess
import sys
from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings
from app.domain.study.entities import SchedulerSnapshot
from app.infrastructure.db.snapshots import decode_snapshot, encode_snapshot
from app.main import create_app

ROOT = Path(__file__).resolve().parents[2]


def snapshot() -> SchedulerSnapshot:
    return SchedulerSnapshot(
        fsrs_card={"opaque": {"fixture": [1, None, True]}},
        scheduler_version="storage-fixture-1",
        serialization_version=1,
        scheduler_parameters={"desired_retention": 0.9},
        due_at=datetime(2026, 12, 26, tzinfo=timezone(timedelta(hours=2))),
        last_reviewed_at=None,
    )


def test_snapshot_roundtrip_preserves_metadata_and_detaches_json() -> None:
    original = snapshot()
    encoded = encode_snapshot(original)
    assert encoded["snapshot_version"] == 1
    assert encoded["due_at"] == "2026-12-25T22:00:00Z"
    decoded = decode_snapshot(encoded)
    assert decoded == original and decoded.due_at.tzinfo == UTC
    decoded.fsrs_card["changed"] = True
    assert "changed" not in original.fsrs_card
    assert decode_snapshot(encoded) == original


@pytest.mark.parametrize("value", [None, 0, 2])
def test_unsupported_snapshot_envelope_fails(value: int | None) -> None:
    encoded = encode_snapshot(snapshot())
    if value is None:
        del encoded["snapshot_version"]
    else:
        encoded["snapshot_version"] = value
    with pytest.raises(ValidationError):
        decode_snapshot(encoded)


@pytest.mark.parametrize("field", ["due_at", "last_reviewed_at"])
def test_snapshot_rejects_naive_dates(field: str) -> None:
    with pytest.raises(ValueError, match="aware timestamp"):
        replace(snapshot(), **{field: datetime(2026, 12, 26)})


def test_catalog_starts_without_database_and_disposes_factory() -> None:
    app = create_app(Settings(database_url="postgresql+asyncpg://unused@127.0.0.1:1/missing"))
    with TestClient(app) as client:
        assert app.state.study_uow_factory is not None
        assert client.get("/healthz").status_code == 200
        assert client.get("/api/v1/questions").status_code == 200
    assert not hasattr(app.state, "study_uow_factory")


@pytest.mark.parametrize(
    "url,selection",
    [
        ("postgresql+asyncpg://unused@127.0.0.1:1/explicit", None),
        ("postgresql+asyncpg://unused@127.0.0.1:1/explicit", "different"),
        ("postgresql+asyncpg://unused@example.invalid/explicit", "explicit"),
        ("postgresql+asyncpg://unused@127.0.0.1/explicit?host=example.invalid", "explicit"),
    ],
)
def test_migration_requires_matching_explicit_local_target(url: str, selection: str | None) -> None:
    args = [sys.executable, "-m", "alembic", "-c", str(ROOT / "alembic.ini")]
    if selection is not None:
        args += ["-x", f"database={selection}"]
    result = subprocess.run(
        [*args, "upgrade", "head"],
        env={**os.environ, "DATABASE_URL": url},
        text=True,
        capture_output=True,
        check=False,
        timeout=15,
    )
    assert result.returncode != 0
    assert "explicitly" in result.stdout or "must match" in result.stdout
    assert url not in result.stdout + result.stderr
