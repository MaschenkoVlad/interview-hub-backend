"""Keep domain and use cases independent of transport, persistence and frameworks."""

import ast
import sys
from importlib.util import resolve_name
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("layer", ["domain", "application"])
def test_inner_layers_import_only_stdlib_and_inner_layers(layer: str) -> None:
    allowed = {"app.domain"}
    if layer == "application":
        allowed.add("app.application")
    failures = []
    for path in sorted((ROOT / "app" / layer).rglob("*.py")):
        package = ".".join(path.relative_to(ROOT).parts[:-1])
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            modules = []
            if isinstance(node, ast.Import):
                modules = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ""
                if node.level:
                    module = resolve_name("." * node.level + module, package)
                modules = [f"{module}.{alias.name}" for alias in node.names]
            for module in modules:
                if module.split(".")[0] in sys.stdlib_module_names:
                    continue
                if not any(
                    module == prefix or module.startswith(prefix + ".") for prefix in allowed
                ):
                    failures.append(f"{path.relative_to(ROOT)}:{node.lineno}: {module}")
    assert not failures, "Forbidden dependencies:\n" + "\n".join(failures)
