"""Run from any working directory: uv run python scripts/lint_content.py."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.infrastructure.content.cli import run  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(run(manifest=False))
