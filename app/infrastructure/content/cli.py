"""Local offline build commands; stdout is deterministic and errors exit nonzero."""

import argparse
import json
import sys
from pathlib import Path

from app.core.config import DEFAULT_CONTENT_DIR
from app.infrastructure.content.content_index import build_content_index
from app.infrastructure.content.errors import ContentValidationError


def run(*, manifest: bool) -> int:
    parser = argparse.ArgumentParser(description="Validate the complete local content catalog.")
    parser.add_argument("--content-dir", type=Path, default=DEFAULT_CONTENT_DIR)
    arguments = parser.parse_args()
    try:
        index = build_content_index(arguments.content_dir)
    except ContentValidationError as error:
        print(f"content_invalid: {error}", file=sys.stderr)
        return 1
    if manifest:
        print(
            json.dumps(
                {
                    "totalCards": index.total_cards,
                    "publishedCards": len(index.by_id),
                    "byId": list(index.by_id),
                    "byTopic": {
                        key: [question.id for question in questions]
                        for key, questions in index.by_topic.items()
                    },
                    "byTrack": {
                        key: [question.id for question in questions]
                        for key, questions in index.by_track.items()
                    },
                    "aliases": dict(index.aliases),
                },
                indent=2,
                sort_keys=True,
            )
        )
    else:
        print(f"Content valid: {index.total_cards} cards, {len(index.by_id)} published.")
    return 0
