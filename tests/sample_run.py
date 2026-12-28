"""A finished run of the core study with invented numbers, so the tables and the site
can be tested without measuring anything: ``python -m tests.sample_run <directory>``."""

import json
import sys
from pathlib import Path
from typing import Any

from bench_lib.catalog.registry import CODECS, NULL_CODECS
from bench_lib.execution.rundir import CONTRACT, RunDir
from bench_lib.execution.task import Row, typed
from bench_lib.study.core import core

PHOTOS = [f"invented-{n}" for n in range(9)]
WIDTH, HEIGHT = 1200, 800
# So that the pages show one of each.
TOO_SLOW = "gamut-avif-encode@effort-3"
BROKEN = "zenpng-encode"
STUDY = core("test")


def row(series: str, codec: str, label: str, photo: str, **values: Any) -> Row:
    """A result; what is not given is plausible."""
    size = values.pop("bpp", 1.0)
    known = {
        "index": 0,
        "task_id": f"{series} {label} {photo} {values.get('lossless')}",
        "series": series,
        "role": "usual",
        "codec": codec,
        "format": CODECS[codec].format,
        "type": CODECS[codec].operation,
        "label": label,
        "settings": {},
        "lossless": False,
        "timed": False,
        "input_path": f"/x/{photo}.ppm",
        "source_path": f"/x/{photo}.ppm",
        "error": None,
        "slow": False,
        "width": WIDTH,
        "height": HEIGHT,
        "megapixels": WIDTH * HEIGHT / 1e6,
        "filesize": round(size * WIDTH * HEIGHT / 8),
        "bpp": size,
        "time_s": 0.1,
        "metric_basis": "source",
        "ssimulacra2": 100.0,
        "iw_ssim": 1.0,
        "butteraugli": 0.0,
        "psnr": None,
        "bit_exact": None,
        "bit_exact_diff_count": None,
        "rgb_max_diff": None,
        "planes_exact": None,
        "planes_diff_count": None,
    }
    if values.get("error"):
        measured = list(known)[list(known).index("width") :]
        known |= dict.fromkeys(measured)
    return typed(Row, known | values)


def rows() -> list[Row]:
    made = []
    for n, s in enumerate(STUDY.encoders):
        points = s.points
        for step, point in enumerate(points):
            quality = step / max(len(points) - 1, 1)
            for p, photo in enumerate(PHOTOS):
                values: dict[str, Any] = {
                    "role": s.role,
                    "lossless": s.lossless,
                    "settings": point.settings.params(),
                    "bpp": (0.8 + (n % 7) / 10) * (1 + p / 10) * 0.15 * 30**quality,
                }
                if s.lossless:
                    values |= {"bit_exact": True, "bpp": 9 + n % 5 - quality}
                else:
                    values |= {
                        "ssimulacra2": 20 + 72 * quality,
                        "iw_ssim": 0.90 + 0.095 * quality,
                        "butteraugli": 6 - 5.5 * quality,
                        "psnr": 28 + 16 * quality,
                    }
                if s.name == TOO_SLOW:
                    values |= {"error": "took over 10 s", "slow": True}
                if s.name == BROKEN and step == 0 and p == 0:
                    values |= {"error": "crashed"}
                codec = s.settings.codec
                made.append(row(s.name, codec, point.label, photo, **values))
    for given in STUDY.inputs:
        for name in STUDY.decoders:
            codec = CODECS[name]
            wanted = given.needs is None or given.needs in codec.accepts
            if codec.format != given.made_by.format or not wanted:
                continue
            exact = {"bit_exact": True, "planes_exact": True, "rgb_max_diff": 0}
            lossless = given.made_by.lossless
            made += [
                row(name, name, point.label, photo, lossless=lossless, **exact)
                for point in given.made_by.points
                for photo in PHOTOS
            ]
    for index, r in enumerate(made):
        r["index"] = index
    return made


def _timings(made: list[Row]) -> list[dict]:
    usual = {s.name: s.usual.label for s in STUDY.encoders}
    usual |= {
        name: given.made_by.usual.label
        for given in reversed(STUDY.inputs)
        if given.needs is None
        for name in STUDY.decoders
        if CODECS[name].format == given.made_by.format
    }
    lines = []
    for r in made:
        if r["label"] == usual[r["series"]]:
            line: dict[str, Any] = {
                k: r[k] for k in ("series", "role", "codec", "format", "type")
            }
            line |= {k: r[k] for k in ("label", "source_path")}
            line |= {"name": r["task_id"], "megapixels": WIDTH * HEIGHT / 1e6}
            if not r["error"]:
                line |= {"mean": 0.02 + len(r["series"]) / 100, "stddev": 0.0002}
            lines.append(line)
    for codec in NULL_CODECS:
        line = {"series": codec.name, "codec": codec.name, "format": None}
        line |= {"role": "usual", "type": codec.operation, "label": "null"}
        line |= {"source_path": f"/x/{PHOTOS[0]}.ppm", "name": codec.name}
        lines.append(line | {"megapixels": 0.96, "mean": 0.0005, "stddev": 0.0})
    return lines


MANIFEST: dict[str, Any] = {
    "contract": CONTRACT,
    "timestamp": "2026-01-01T00:00:00+00:00",
    "cpu": "invented",
    "git": {"commit": "0" * 40, "dirty": False},
    "conditions": {"virtual_machine": False},
    "libraries": {"invented": "invented 1.0"},
    "tools": {"hyperfine": "2.0.0"},
    "dataset": {
        "name": "test",
        "description": "invented numbers, for testing the site",
        "homepage": "https://example.invalid/",
        "license": "none",
        "processing": [],
        "photos": {p: {"camera": "Invented", "file": p} for p in PHOTOS},
    },
}


def write(
    folder: str | Path, made: list[Row] | None = None, timed: list[dict] | None = None
) -> Path:
    """Write a run directory; by default the whole invented one."""
    made = rows() if made is None else made
    run = RunDir(folder)
    run.agree_on_plan({"measurements": len(made)})
    STUDY.save(run.path / "study.json")
    run.write("manifest.json", MANIFEST)
    text = "".join(json.dumps(r) + "\n" for r in made)
    run.rows_file((1, 1)).write_text(text)
    lines = _timings(made) if timed is None else timed
    (run.path / "timing").mkdir(exist_ok=True)
    (run.path / "timing" / "times.jsonl").write_text(
        "".join(json.dumps(line) + "\n" for line in lines)
    )
    (run.path / "timing" / "memory.jsonl").write_text(
        "".join(
            json.dumps({"name": t["name"], "peak_rss_kb": 5e4}) + "\n" for t in lines
        )
    )
    return run.path


if __name__ == "__main__":
    write(sys.argv[1])
