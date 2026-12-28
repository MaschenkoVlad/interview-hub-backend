"""Strict safe YAML decoding and frontmatter framing; never execute constructors."""

from collections.abc import Hashable
from typing import Any

import yaml
from yaml.nodes import MappingNode
from yaml.tokens import AliasToken, AnchorToken, TagToken

from app.infrastructure.content.errors import ContentValidationError


class _ContentLoader(yaml.SafeLoader):
    def construct_mapping(self, node: MappingNode, deep: bool = False) -> dict[Hashable, Any]:
        result: dict[Hashable, Any] = {}
        for key_node, value_node in node.value:
            if key_node.tag != "tag:yaml.org,2002:str" or key_node.value == "<<":
                raise ValueError("unsupported_yaml_key")
            key = key_node.value
            if key in result:
                raise ValueError("duplicate_yaml_key")
            # PyYAML's stubs leave this constructor untyped; decoded data is
            # deliberately treated as object and validated by Pydantic afterward.
            result[key] = self.construct_object(value_node, deep=deep)  # type: ignore[no-untyped-call]
        return result


def load_yaml(text: str, source: str) -> object:
    """Decode one ordinary YAML document; reject duplicate keys/tags/anchors.

    Raises ContentValidationError without including input values. No filesystem,
    network or custom object construction is performed.
    """
    try:
        for token in yaml.scan(text, Loader=_ContentLoader):
            if isinstance(token, (AliasToken, AnchorToken, TagToken)):
                raise ContentValidationError("unsupported_yaml_token", source)
        return yaml.load(text, Loader=_ContentLoader)
    except ContentValidationError:
        raise
    except (yaml.YAMLError, ValueError, TypeError, RecursionError):
        raise ContentValidationError("invalid_yaml", source) from None


def split_frontmatter(text: str, source: str) -> tuple[object, str]:
    """Separate exact --- delimiters and normalize CRLF to LF, preserving body text."""
    lines = text.replace("\r\n", "\n").splitlines(keepends=True)
    if not lines or lines[0].rstrip("\n") != "---":
        raise ContentValidationError("missing_frontmatter", source)
    for position, line in enumerate(lines[1:], start=1):
        if line.rstrip("\n") == "---":
            return load_yaml("".join(lines[1:position]), source), "".join(lines[position + 1 :])
    raise ContentValidationError("unclosed_frontmatter", source)
