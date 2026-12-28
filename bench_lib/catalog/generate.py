"""Writes ``settings.py``: one class per codec with every setting it has.

The core study is checked against these classes by ``ty`` and by pydantic, so a
setting that a new version renames or removes breaks the study at once."""

import json
import re
import subprocess
import sys
import tomllib
from functools import cache
from pathlib import Path

from bench_lib.catalog.model import Codec, Setting, Value
from bench_lib.catalog.registry import CODECS, PROJECTS
from bench_lib.paths import PROJECT_ROOT

HEADER = '''"""The settings of every codec. Written by ``./bench docs``; do not edit.

Names, values and limits come from each program's ``--describe``. Descriptions are
the library's own."""

from typing import Annotated, Literal

from pydantic import Field

from bench_lib.catalog.model import Settings as _Settings
'''

SETTINGS_FILE = Path(PROJECT_ROOT) / "bench_lib" / "catalog" / "settings.py"
MAX_DESCRIPTION = 240


def class_name(codec: str) -> str:
    return "".join(part.capitalize() for part in codec.split("-"))


@cache
def _upstream(project: str) -> dict:
    path = Path(PROJECT_ROOT, PROJECTS[project].folder, "upstream.lock")
    return tomllib.loads(path.read_text())["items"]


def description(codec: Codec, setting: Setting) -> str:
    """What the library says about a setting, cut after a whole sentence."""
    items = _upstream(codec.project)
    said = next((d for u in setting.upstream if (d := items[u].get("doc"))), "")
    said = re.sub(r"\[`([^`]*)`\](\([^)]*\))?", r"\1", said).replace("`", "")
    said = said.removeprefix("Returns a copy of this encoder ")
    if len(said) <= MAX_DESCRIPTION:
        return said
    end = max(said.rfind(mark, 0, MAX_DESCRIPTION) for mark in (". ", ") ", "; "))
    if end < 40:
        end = said.rfind(" ", 0, MAX_DESCRIPTION)
        return said[:end] + " …"
    return said[: end + 1].rstrip(";")


def number(value: float) -> Value:
    return int(value) if float(value).is_integer() else value


def values(setting: Setting) -> str:
    """For people: ``0 to 100``, or the choices."""
    if setting.kind == "choice":
        return ", ".join(setting.choices)
    if setting.kind == "bool":
        return "true, false"
    if setting.min is None or setting.max is None:
        return setting.kind
    return f"{number(setting.min)} to {number(setting.max)}"


def _field(codec: Codec, setting: Setting) -> str:
    kind = setting.kind
    if set(setting.choices) == {"true", "false"}:
        kind = "bool"
    elif kind == "choice":
        kind = f"Literal[{', '.join(map(json.dumps, setting.choices))}]"
    options = ["default=None"]
    if setting.min is not None and setting.max is not None:
        options += [f"ge={number(setting.min)}", f"le={number(setting.max)}"]
    if said := description(codec, setting):
        options.append(f"description={json.dumps(said, ensure_ascii=False)}")
    return f"    {setting.name}: {kind} | None = Field({', '.join(options)})"


def render() -> str:
    out = [HEADER]
    for codec in CODECS.values():
        out.append(f"class {class_name(codec.name)}(_Settings):")
        tag = json.dumps(codec.name)
        out.append(f"    codec: Literal[{tag}] = {tag}")
        out += [_field(codec, setting) for setting in codec.settings]
        out.append("")
    union = " | ".join(class_name(name) for name in CODECS)
    out.append(f'AnySettings = Annotated[{union}, Field(discriminator="codec")]')
    text = "\n".join(out) + "\n"
    ruff = Path(sys.executable).parent / "ruff"
    return subprocess.run(
        [ruff, "format", "--stdin-filename", SETTINGS_FILE, "-"],
        input=text,
        capture_output=True,
        check=True,
        text=True,
    ).stdout
