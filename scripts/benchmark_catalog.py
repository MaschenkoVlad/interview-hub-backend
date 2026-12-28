"""Nonbinding local catalog timings on temporary synthetic 50/500/2000-card trees.

Measures startup and warm in-process HTTP (routing + serialization, no TCP or DB).
Fixtures are disposable load data, not educational content or editorial approval.
"""

import argparse
import json
import math
import platform
import statistics
import sys
import tempfile
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

import yaml
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.core.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402


def write_fixture(root: Path, size: int) -> None:
    """Create only synthetic, published test records inside a new temporary root."""
    (root / "taxonomy").mkdir()
    (root / "questions").mkdir()
    topics = [
        {"id": f"topic-{i}", "slug": f"topic-{i}", "title": f"Synthetic topic {i}"}
        for i in range(5)
    ]
    concepts = [
        {"id": f"concept-{i}", "slug": f"concept-{i}", "title": "Load fixture", "topic_id": t["id"]}
        for i, t in enumerate(topics)
    ]
    tracks = [
        {
            "id": "synthetic-track",
            "slug": "synthetic-track",
            "title": "Load fixture",
            "topics": [{"topic_id": topic["id"], "weight": 1} for topic in topics],
        }
    ]
    for name, records in (("tracks", tracks), ("topics", topics), ("concepts", concepts)):
        (root / "taxonomy" / f"{name}.yaml").write_text(
            yaml.safe_dump({name: records}), encoding="utf-8"
        )
    (root / "aliases.yaml").write_text("aliases: []\n", encoding="utf-8")
    for i in range(size):
        identifier = f"synthetic-{i:05d}"
        frontmatter = {
            "id": identifier,
            "slug": identifier,
            "title": f"Synthetic load record {i}",
            "topic_id": f"topic-{i % 5}",
            "concept_id": f"concept-{i % 5}",
            "difficulty": "middle",
            "priority": "core",
            "estimated_minutes": 2,
            "status": "published",
            "content_revision": 1,
        }
        body = (
            "\n## Quick Answer\n\nSynthetic load data, not a teaching card.\n"
            "\n## Standard Answer\n\n"
            + "Placeholder text for parser and response serialization measurements. " * 16
            + "\n\n## Code Examples\n\n```javascript\n// Display-only fixture.\n```\n"
        )
        (root / "questions" / f"{identifier}.md").write_text(
            "---\n" + yaml.safe_dump(frontmatter) + "---\n" + body, encoding="utf-8"
        )


def measure(size: int, samples: int) -> dict[str, object]:
    with tempfile.TemporaryDirectory(prefix="interview-hub-benchmark-") as temporary:
        root = Path(temporary)
        write_fixture(root, size)
        content_bytes = sum(path.stat().st_size for path in root.rglob("*.md"))
        # Explicit constructed settings prevent reading operator environment/.env.
        app = create_app(Settings.model_construct(app_env="test", content_dir=root))
        started = perf_counter()
        with TestClient(app) as client:
            startup_ms = (perf_counter() - started) * 1000
            assert client.get("/api/v1/questions").json()["total"] == size
            timings = {}
            with patch(
                "pathlib.Path.read_text",
                side_effect=AssertionError("Warm HTTP read the filesystem"),
            ):
                for name, endpoint in (
                    ("topics", "/api/v1/topics"),
                    ("questions", "/api/v1/questions?limit=20"),
                    ("detail", f"/api/v1/questions/synthetic-{size - 1:05d}"),
                ):
                    assert client.get(endpoint).status_code == 200  # Warm the route.
                    elapsed = []
                    for _ in range(samples):
                        started = perf_counter()
                        response = client.get(endpoint)
                        elapsed.append((perf_counter() - started) * 1000)
                        assert response.status_code == 200
                    timings[name] = {
                        "p50_ms": round(statistics.median(elapsed), 3),
                        "p95_ms": round(sorted(elapsed)[math.ceil(samples * 0.95) - 1], 3),
                        "max_ms": round(max(elapsed), 3),
                    }
        return {
            "cards": size,
            "markdown_bytes": content_bytes,
            "startup_ms": round(startup_ms, 3),
            "warm_http": timings,
        }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=int, default=100)
    arguments = parser.parse_args()
    if arguments.samples < 20:
        parser.error("--samples must be at least 20 for a meaningful p95 sample")
    results = [measure(size, arguments.samples) for size in (50, 500, 2000)]
    print(
        json.dumps(
            {
                "python": platform.python_version(),
                "platform": platform.system(),
                "machine": platform.machine(),
                "samples_per_route": arguments.samples,
                "transport": "in-process TestClient; no TCP, DB or external network",
                "results": results,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
