"""Every codec that can be measured, read from the codec folders.

Nothing here is written by hand: a new folder in ``implementations/`` is a new
codec. ``settings.json`` and ``upstream.lock`` are written by ``./bench review``."""

import json
import tomllib
from pathlib import Path
from typing import Any

from bench_lib.catalog.model import ImageFormat, Project, TunedOn, text
from bench_lib.paths import PROJECT_ROOT

FOLDERS = Path(PROJECT_ROOT) / "implementations"

# What `[[upstream]]` holds is for the lock tool.
_LOCK_ONLY = {"upstream"}


def _codec(project: dict[str, Any], name: str, settings: list[dict]) -> dict[str, Any]:
    build = project["build"]
    # Both null codecs have programs of the same name.
    program = "bench-" + name.replace(project["name"], Path(project["folder"]).name, 1)
    folder = "target/release" if build == "rust" else f"{project['folder']}/build"
    return {
        "name": name,
        "operation": name.rsplit("-", 1)[1],
        "format": project.get("format"),
        "project": project["name"],
        "build": build,
        "language": project["language"],
        "program": f"{folder}/{program}",
        "settings": settings,
        "accepts": project.get("accepts", []),
    }


def _check_sources(path: Path, project: Project, cited: dict[str, Any]) -> None:
    """A source is a web page, or a file whose changes the lock reports."""
    for fact in (*project.recommended, *project.tuned_on):
        if not fact.source.startswith("https://") and fact.source not in cited:
            raise ValueError(
                f"{path}: list {fact.source} under `cited`, so it is watched"
            )


def read(folder: Path) -> Project:
    path = folder / "codec.toml"
    facts = tomllib.loads(path.read_text())
    lock = tomllib.loads((folder / "upstream.lock").read_text())
    described = json.loads((folder / "settings.json").read_text())
    project = {
        "name": folder.name,
        "build": folder.parent.name,
        "folder": str(folder.relative_to(PROJECT_ROOT)),
        **{k: v for k, v in facts.items() if k not in _LOCK_ONLY},
    }
    project["codecs"] = [_codec(project, *entry) for entry in described.items()]
    project["libraries"] = [
        {"name": name, "version": version, **lock["about"][name]}
        for name, version in lock["versions"].items()
    ]
    # As JSON, where a list may become a tuple and a word an enum, but nothing else.
    read = Project.model_validate_json(json.dumps(project))
    _check_sources(path, read, lock["cited"])
    return read


def folders() -> list[Path]:
    """Without new ones that ``./bench review --accept`` has not seen yet."""
    return sorted(path.parent for path in FOLDERS.glob("*/*/settings.json"))


# By format, then name.
PROJECTS = {
    p.name: p
    for p in sorted(
        map(read, folders()),
        key=lambda p: (list(ImageFormat).index(p.format) if p.format else -1, p.name),
    )
}
CODECS = {codec.name: codec for p in PROJECTS.values() for codec in p.codecs}
# They only read their input, which shows what the measuring itself costs.
NULL_CODECS = [codec for codec in CODECS.values() if codec.format is None]


def project_of(codec: str) -> Project:
    return PROJECTS[CODECS[codec].project]


def tuned_on(codec: str, params: dict[str, str]) -> TunedOn | None:
    """What an encoder's authors optimized it for with these settings, if they say."""
    for claim in project_of(codec).tuned_on:
        if {k: text(v) for k, v in claim.when.items()}.items() <= params.items():
            return claim
    return None
