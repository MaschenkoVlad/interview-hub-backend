"""Export/check the deterministic versioned API schema without startup or I/O adapters."""

import argparse
import difflib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.composition import build_app  # noqa: E402
from app.core.config import Settings  # noqa: E402
from app.core.version import API_VERSION  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="Fail on drift; never write the artifact."
    )
    parser.add_argument(
        "--output", type=Path, default=ROOT / "docs/openapi" / f"v{API_VERSION}.json"
    )
    arguments = parser.parse_args()
    # Export is independent of operator environment/.env. Known settings defaults
    # suffice for route registration; lifespan never runs and adapters never load.
    schema = build_app(Settings.model_construct()).openapi()
    generated = json.dumps(schema, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    if arguments.check:
        if not arguments.output.is_file():
            print(f"Missing OpenAPI artifact: {arguments.output}", file=sys.stderr)
            return 1
        expected = arguments.output.read_text(encoding="utf-8")
        if expected != generated:
            sys.stderr.writelines(
                difflib.unified_diff(
                    expected.splitlines(keepends=True),
                    generated.splitlines(keepends=True),
                    fromfile="pinned OpenAPI",
                    tofile="generated OpenAPI",
                )
            )
            return 1
        print(f"OpenAPI v{API_VERSION} matches the pinned artifact.")
        return 0
    arguments.output.parent.mkdir(parents=True, exist_ok=True)
    arguments.output.write_text(generated, encoding="utf-8")
    print(f"Exported OpenAPI v{API_VERSION} to {arguments.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
