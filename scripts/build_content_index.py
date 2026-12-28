"""Build the in-memory snapshot and print its deterministic diagnostic manifest."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.infrastructure.content.cli import run  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(run(manifest=True))
