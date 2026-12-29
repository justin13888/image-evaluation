"""Write what the site needs: one JSON file, and the tables as CSV downloads."""

import json
import types
from pathlib import Path
from typing import (
    Any,
    Literal,
    Union,
    get_args,
    get_origin,
    get_type_hints,
    is_typeddict,
)

from bench_lib.analysis import columns, tables
from bench_lib.catalog.references import USUAL_ENCODERS
from bench_lib.execution.rundir import RunDir
from bench_lib.execution.task import Row, typed
from bench_lib.study.model import Study


def _run(run: Path, study: Study, rows: list[Row]) -> columns.Run:
    manifest = RunDir(run).manifest()
    dataset = manifest["dataset"]
    names = sorted({Path(r["source_path"]).stem for r in rows})
    # Here, for the same reason as in cli.py.
    from bench_lib.study.core import core

    usual = core(study.dataset)
    limits = []
    if manifest["git"].get("dirty"):
        limits.append("the code had uncommitted changes")
    if (study.encoders, study.decoders) != (usual.encoders, usual.decoders):
        limits.append("this is not the whole core study")
    if study.photos:
        limits.append(
            f"only {len(names)} photo{'s were' if len(names) > 1 else ' was'} used"
        )
    if failed := sum(bool(r["error"]) and not r["slow"] for r in rows):
        limits.append(f"{failed} measurements failed")
    return {
        "dataset": dataset["name"],
        "dataset_description": dataset["description"],
        "dataset_homepage": dataset["homepage"],
        "dataset_license": dataset["license"],
        "processing": dataset["processing"],
        "photos": [
            typed(
                columns.Photo, {k: facts.get(k) for k in columns.Photo.__annotations__}
            )
            for name, facts in dataset["photos"].items()
            if name in names and facts.get("camera")
        ],
        "images": len(names),
        "image_names": names,
        "measurements": sum(r["type"] == "encode" for r in rows),
        "date": manifest["timestamp"][:10],
        "commit": manifest["git"]["commit"],
        "cpu": manifest["cpu"],
        "virtual_machine": manifest["conditions"]["virtual_machine"],
        "limit_s": study.limit_s,
        "libraries": manifest["libraries"] | manifest["tools"],
        "limits": limits,
    }


def _nothing_missing(codecs: list[columns.CodecRow]) -> None:
    missing = [
        row["name"]
        for row in codecs
        if not row["measured"] + row["over_limit"] + row["failed"]
    ]
    if missing:
        raise ValueError(f"the study names these, but has no row: {', '.join(missing)}")


def write(run: str | Path, site: str | Path) -> None:
    run, site = Path(run), Path(site)
    study, rows = tables.study_of(run), tables.load(run)
    timed = tables.timings(run)
    curves = tables.rate_distortion(rows, timed)
    data: columns.Site = {
        "run": _run(run, study, rows),
        "scores": [
            {"metric": metric, "score": score, "name": name}
            for metric, scores in tables.SCORES.items()
            for score, name in scores.items()
        ],
        "usual": {str(format): name for format, name in USUAL_ENCODERS.items()},
        "codecs": tables.codecs(study, rows),
        "rate_distortion": [p for p in curves if p["photo"] == "all"],
        "sizes": tables.sizes(rows),
        "sizes_in_format": tables.sizes(rows, reference=None),
        "by_quality": tables.by_quality(rows),
        "lossless": tables.lossless(rows, timed),
        "lossless_checks": tables.lossless_checks(rows),
        "speed": tables.speed(run),
        "decoders": tables.decoders(rows),
    }
    _nothing_missing(data["codecs"])
    (site / "src" / "data").mkdir(parents=True, exist_ok=True)
    (site / "src" / "data" / "run.json").write_text(json.dumps(data, indent=1) + "\n")
    downloads = site / "public" / "data"
    downloads.mkdir(parents=True, exist_ok=True)
    # Drawn when a reader picks a single photo.
    photos = sorted({p["photo"] for p in curves} - {"all"})
    (downloads / "photos.json").write_text(
        json.dumps({name: [p for p in curves if p["photo"] == name] for name in photos})
    )
    files = {k: v for k, v in data.items() if k not in ("run", "scores", "usual")}
    for name, table in (files | {"results": tables.results(rows)}).items():
        path = downloads / f"{name.replace('_', '-')}.csv"
        path.write_text(tables.render(table, "csv") + "\n")  # ty: ignore[invalid-argument-type]


_WORDS = {str: "string", int: "number", float: "number", bool: "boolean"}


def _type(hint: Any) -> str:
    """A Python type as TypeScript."""
    parts = get_args(hint)
    origin = get_origin(hint)
    if hint is type(None):
        return "null"
    if hint in _WORDS:
        return _WORDS[hint]
    if is_typeddict(hint):
        return hint.__name__
    if origin is Literal:
        return " | ".join(json.dumps(part) for part in parts)
    if origin in (Union, types.UnionType):
        return " | ".join(map(_type, parts))
    if origin is list:
        return f"{_type(parts[0])}[]"
    if origin is dict:
        return f"Record<{_type(parts[0])}, {_type(parts[1])}>"
    raise TypeError(f"no TypeScript for {hint}")


def typescript() -> str:
    """``site/src/tables.ts``."""
    out = [
        "// Written by ./bench docs from bench_lib/analysis/columns.py. Do not edit."
    ]
    for table in vars(columns).values():
        if is_typeddict(table):
            out.append(f"export interface {table.__name__} {{")
            fields = get_type_hints(table).items()
            out += [f"  {name}: {_type(hint)};" for name, hint in fields]
            out.append("}")
    return "\n".join(out) + "\n"
