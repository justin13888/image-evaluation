"""Each layer may import only itself and the layers before it. See docs/architecture.md."""

import ast
from pathlib import Path

ROOT = Path(__file__).parent.parent / "bench_lib"

# From the codecs up to what people see. Photos are a side input to execution.
LAYERS = ["base", "catalog", "study", "datasets", "execution", "analysis", "cli"]
BASE = {"colour", "console", "imageprep", "paths", "toolchain"}


def _layer(module: str) -> str:
    """``execution.score`` is in the layer ``execution``."""
    name = module.split(".")[0]
    return "base" if name in BASE else name


def _imports(path: Path) -> list[str]:
    found = []
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.ImportFrom) and node.module:
            if node.module == "bench_lib":
                found += [alias.name for alias in node.names]
            elif node.module.startswith("bench_lib."):
                found.append(node.module.removeprefix("bench_lib."))
        elif isinstance(node, ast.Import):
            found += [
                alias.name.removeprefix("bench_lib.")
                for alias in node.names
                if alias.name.startswith("bench_lib.")
            ]
    return found


def test_layers_import_only_what_comes_before_them():
    wrong = []
    for path in sorted(ROOT.rglob("*.py")):
        module = ".".join(path.relative_to(ROOT).with_suffix("").parts)
        if module == "__init__":
            continue
        for imported in _imports(path):
            if LAYERS.index(_layer(imported)) > LAYERS.index(_layer(module)):
                wrong.append(f"{module} imports {imported}")
    assert not wrong, "\n".join(wrong)
