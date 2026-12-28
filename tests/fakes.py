"""Codecs that are small scripts, so that behaviour can be tested without building."""

import sys
from pathlib import Path
from typing import Any

from bench_lib.catalog.model import Codec, ImageFormat, Operation
from bench_lib.execution.task import Task

GREY = b"P6\n1 1\n255\n\x80\x80\x80"


def codec(
    folder: Path,
    body: str,
    name: str = "fake-encode",
    format: ImageFormat = ImageFormat.JPEG,
) -> Codec:
    """``body`` is Python. It can use ``option(name)`` and ``params``."""
    path = folder / name
    path.write_text(
        f"#!{sys.executable}\n"
        "import sys, time\n"
        "def option(name): return sys.argv[sys.argv.index(name) + 1]\n"
        "params = dict(a.split('=') for a in sys.argv if '=' in a)\n"
        f"{body}\n"
    )
    path.chmod(0o755)
    return Codec(
        name=name,
        operation=Operation(name.rsplit("-", 1)[1]),
        format=format,
        project="fake",
        build="cpp",
        language="python",
        program=str(path),
        settings=(),
    )


def writes(content: bytes) -> str:
    return f"open(option('--output'), 'wb').write({content!r})"


def photo(folder: Path, name: str = "photo", content: bytes = GREY) -> str:
    path = folder / f"{name}.ppm"
    path.write_bytes(content)
    return str(path)


def task(made: Codec, source: str, label: str = "quality-80", **more) -> Task:
    given: dict[str, Any] = {
        "series": made.name,
        "unit": made.name,
        "input_path": source,
        "source_path": source,
    }
    return Task(codec=made, role="usual", label=label, **given | more)
