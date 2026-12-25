"""Every number we publish comes from one of these tables.

The CLI, the site and the blog figures all read them, so they cannot disagree.
Rows are plain dictionaries: easy to write as CSV and easy to check by hand."""

import csv
import io
import json
import math
import re
from collections import defaultdict
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any

from bench_lib.analysis.bdrate import (
    MIN_IMAGES,
    Comparison,
    compare,
    rates_at,
    translate,
    verdict,
)
from bench_lib.analysis.targets import tuned_on
from bench_lib.models import is_effort_series

Row = dict[str, Any]

# What most software already uses, so "how much would I save by switching?" has
# one meaning everywhere.
OVERALL_REFERENCE = "libjpeg-turbo-encode"
FORMAT_REFERENCES = {
    "jpeg": "libjpeg-turbo-encode",
    "webp": "libwebp-encode",
    "avif": "libavif-encode",
    "jxl": "libjxl-encode",
}

HEADLINE_METRICS = ("ssimulacra2", "iw_ssim")

# SSIMULACRA2 ranges, using the scale its authors publish: 50 is medium quality,
# 70 high, 80 very high (vendor/libjxl/tools/ssimulacra2_main.cc).
QUALITY_GRID = tuple(float(q) for q in range(50, 81, 2))
BANDS = {"medium to high": (50.0, 70.0), "high to very high": (70.0, 80.0)}


def load(run: str | Path) -> list[Row]:
    path = Path(run) / "quality" / "metrics.json"
    if not path.exists():
        raise FileNotFoundError(f"{run} has no finished quality results")
    return json.loads(path.read_text())


def results(rows: Iterable[Row]) -> list[Row]:
    """One line per encode. Failed ones stay, with their error."""
    return [
        {
            "encoder": r["impl"],
            "format": r["format"],
            "setting": r["label"],
            "image": Path(r["source_path"]).stem,
            "megapixels": round(r["megapixels"], 2),
            "lossless": r["lossless"],
            "bytes": r["filesize"],
            "bpp": r["bpp"],
            "ssimulacra2": r["ssimulacra2"],
            "iw_ssim": r["iw_ssim"],
            "butteraugli": r["butteraugli"],
            "psnr": r["psnr"],
            "error": r["error"],
        }
        for r in rows
        if r["type"] == "encode"
    ]


def _curves(rows: Iterable[Row], metric: str) -> dict[str, dict[str, list]]:
    curves: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(list))
    for r in rows:
        if r["type"] == "encode" and not r["lossless"] and not r["error"]:
            curves[r["impl"]][r["source_path"]].append((r["bpp"], r[metric]))
    return curves


def _band_per_image(
    rows: Iterable[Row], reference: str, limits: tuple[float, float]
) -> dict[str, dict[str, tuple[float, float]]]:
    """The quality range of every image, for each headline metric.

    IW-SSIM has no published scale and depends heavily on the image, so its range
    is what the reference encoder scores at the SSIMULACRA2 limits. Both metrics
    then judge the same part of the curve, and every encoder gets the same range."""
    pairs: dict[str, list] = defaultdict(list)
    for r in rows:
        if r["impl"] == reference and not r["error"]:
            pairs[r["source_path"]].append((r["ssimulacra2"], r["iw_ssim"]))
    bands: dict[str, dict] = {"ssimulacra2": {}, "iw_ssim": {}}
    for image, points in pairs.items():
        low, high = (translate(points, limit) for limit in limits)
        bands["ssimulacra2"][image] = limits
        if low is not None and high is not None and low < high:
            bands["iw_ssim"][image] = (low, high)
    return bands


def sizes(
    rows: Sequence[Row],
    reference: str | None = OVERALL_REFERENCE,
) -> list[Row]:
    """Size of each lossy encoder against a reference at equal quality.

    ``reference=None`` compares each encoder with the usual one of its format."""
    formats = {r["impl"]: r["format"] for r in rows if r["type"] == "encode"}
    curves = {metric: _curves(rows, metric) for metric in HEADLINE_METRICS}
    table = []
    for encoder in sorted(curves[HEADLINE_METRICS[0]]):
        against = reference or FORMAT_REFERENCES[formats[encoder]]
        if against not in curves[HEADLINE_METRICS[0]]:
            raise ValueError(f"the reference {against} is not in this run")
        if encoder == against:
            continue
        for band, limits in BANDS.items():
            ranges = _band_per_image(rows, against, limits)
            found: dict[str, Comparison] = {
                m: compare(curves[m][encoder], curves[m][against], ranges[m])
                for m in HEADLINE_METRICS
            }
            row: Row = {
                "encoder": encoder,
                "format": formats[encoder],
                "series": "effort" if is_effort_series(encoder) else "main",
                "tuned_on": tuned_on(encoder),
                "against": against,
                "band": band,
                "verdict": verdict(found),
            }
            for metric, c in found.items():
                row |= {
                    f"{metric}_percent": c.percent,
                    f"{metric}_low": c.low,
                    f"{metric}_high": c.high,
                    f"{metric}_images": f"{c.images_used}/{c.images_total}",
                }
            table.append(row)
    return table


def by_quality(rows: Sequence[Row]) -> list[Row]:
    """Size against the usual encoder of the format, at each SSIMULACRA2 score.

    Every point of a line averages the same images, those that both encoders cover
    from end to end. Otherwise a line could bend only because images dropped out."""
    formats = {r["impl"]: r["format"] for r in rows if r["type"] == "encode"}
    curves = _curves(rows, "ssimulacra2")
    table = []
    for encoder in sorted(curves):
        against = FORMAT_REFERENCES[formats[encoder]]
        if encoder == against or against not in curves or is_effort_series(encoder):
            continue
        ratios = []
        images = curves[encoder].keys() | curves[against].keys()
        for image in curves[encoder].keys() & curves[against].keys():
            pair = (curves[encoder][image], curves[against][image])
            sizes_at = [rates_at(curve, QUALITY_GRID) for curve in pair]
            if sizes_at[0] is not None and sizes_at[1] is not None:
                ratios.append(sizes_at[0] - sizes_at[1])
        if len(ratios) < MIN_IMAGES:
            continue
        for score, value in zip(QUALITY_GRID, sum(ratios) / len(ratios)):
            table.append(
                {
                    "encoder": encoder,
                    "format": formats[encoder],
                    "against": against,
                    "ssimulacra2": score,
                    "percent": 100 * (math.exp(value) - 1),
                    "images": f"{len(ratios)}/{len(images)}",
                }
            )
    return table


_TIMED_NAME = re.compile(
    r"(?P<impl>\S+) \((?P<format>\w+), (?P<type>\w+), (?P<label>\S+), t(?P<threads>\d+), "
    r"(?P<file>.+)\)"
)


def speed(run: str | Path) -> list[Row]:
    """Speed and memory of everything timed under controlled conditions.

    Output is discarded, so writing files is not timed. Starting the process and
    reading the input once are, spread over many passes; the null codecs show how
    little that is."""
    folder = Path(run) / "performance"
    if not (folder / "raw.json").exists():
        return []
    # A timed file is an image or something encoded from it.
    pixels = {Path(r["source_path"]).stem: r["megapixels"] for r in load(run)}
    memory: dict[str, float] = {}
    if (folder / "memory.csv").exists():
        with open(folder / "memory.csv") as f:
            for r in csv.DictReader(f):
                if r["peak_rss_kb"]:
                    memory[r["name"]] = float(r["peak_rss_kb"]) * 1024
    groups: dict[tuple, list] = defaultdict(list)
    for result in json.loads((folder / "raw.json").read_text())["results"]:
        name = _TIMED_NAME.fullmatch(result["command"])
        if name is None:
            raise ValueError(f"unexpected timing name {result['command']!r}")
        megapixels = pixels[name["file"].split(".")[0]]
        key = (name["type"], name["format"], name["impl"], name["label"])
        groups[(*key, int(name["threads"]))].append((megapixels, result))
    table = []
    for (operation, fmt, impl, label, threads), timed in sorted(groups.items()):
        total = sum(mp for mp, _ in timed)
        seconds = sum(r["mean"] for _, r in timed)
        used = [
            memory[r["command"]] / (mp * 1e6)
            for mp, r in timed
            if r["command"] in memory
        ]
        table.append(
            {
                "codec": impl,
                "format": fmt,
                "operation": operation,
                "setting": label,
                "threads": "one" if threads == 1 else "all",
                "megapixels_per_second": total / seconds,
                # The least steady image: a mean of spreads would hide it.
                "spread_percent": max(
                    100 * (r["stddev"] or 0) / r["mean"] for _, r in timed
                ),
                "bytes_per_pixel": sum(used) / len(used) if used else None,
                "images": len(timed),
            }
        )
    return table


def lossless(rows: Iterable[Row]) -> list[Row]:
    """Total size of each lossless setting over images every setting finished."""
    groups: dict[tuple, dict[str, Row]] = defaultdict(dict)
    for r in rows:
        if r["type"] == "encode" and r["lossless"] and not r["error"]:
            key = (r["impl"], r["format"], r["label"])
            groups[key][r["source_path"]] = r
    if not groups:
        return []
    shared = set.intersection(*(set(images) for images in groups.values()))
    everything = set.union(*(set(images) for images in groups.values()))
    table = []
    for (impl, fmt, label), images in groups.items():
        kept = [images[i] for i in shared]
        pixels = sum(r["width"] * r["height"] for r in kept)
        table.append(
            {
                "encoder": impl,
                "format": fmt,
                "setting": label,
                "bpp": 8 * sum(r["filesize"] for r in kept) / pixels
                if pixels
                else None,
                "images": f"{len(shared)}/{len(everything)}",
            }
        )
    return sorted(table, key=lambda r: (r["bpp"] is None, r["bpp"]))


def render(table: Sequence[Row], style: str) -> str:
    if style == "json":
        return json.dumps(table, indent=2)
    columns = list(table[0]) if table else []
    if style == "csv":
        out = io.StringIO()
        writer = csv.DictWriter(out, columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(table)
        return out.getvalue().rstrip("\n")

    def cell(value: Any) -> str:
        if value is None:
            return "–"
        text = f"{value:.4g}" if isinstance(value, float) else str(value)
        return text.replace("|", "\\|")

    lines = [columns, ["---"] * len(columns)]
    lines += [[cell(row[c]) for c in columns] for row in table]
    return "\n".join("| " + " | ".join(line) + " |" for line in lines)
