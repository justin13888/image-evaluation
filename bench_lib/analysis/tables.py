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
    covered,
    rates_at,
    translate,
    verdict,
)
from bench_lib.analysis.targets import tuned_on
from bench_lib.catalog.references import decode_approx_expected, decode_judged_on_planes
from bench_lib.catalog.schemas import is_effort_series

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

METRICS = ("ssimulacra2", "iw_ssim", "butteraugli")

# SSIMULACRA2 ranges, using the scale its authors publish: 30 is low quality, 50
# medium, 70 high, 80 very high, 85 excellent (vendor/libjxl/tools/
# ssimulacra2_main.cc). They leave no gap, so no part of the scale goes unshown.
BANDS = {
    "low to medium": (30.0, 50.0),
    "medium to high": (50.0, 70.0),
    "high to very high": (70.0, 80.0),
    "very high to excellent": (80.0, 85.0),
}
# Size against quality is drawn wherever both encoders reach, and at least here.
QUALITY_CORE = (50.0, 80.0)
QUALITY_GRID = tuple(float(q) for q in range(20, 93, 2))
_LOWER_IS_BETTER = {"butteraugli"}


def judges(band: str) -> tuple[str, ...]:
    """The metrics that must agree before a claim is made in a quality range.

    SSIMULACRA2 and IW-SSIM judge everywhere. From 80 up, IW-SSIM scores bunch
    together, and Butteraugli joins: its authors call it reliable for barely
    noticeable differences, which is what is left there, and not beyond."""
    return METRICS if BANDS[band][0] >= 80 else METRICS[:2]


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


def _score(row: Row, metric: str) -> float:
    """A metric's value, turned around if needed so that higher is better."""
    return -row[metric] if metric in _LOWER_IS_BETTER else row[metric]


def _curves(rows: Iterable[Row], metric: str) -> dict[str, dict[str, list]]:
    curves: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(list))
    for r in rows:
        if r["type"] == "encode" and not r["lossless"] and not r["error"]:
            curves[r["impl"]][r["source_path"]].append((r["bpp"], _score(r, metric)))
    return curves


def _band_per_image(
    rows: Iterable[Row], reference: str, limits: tuple[float, float]
) -> dict[str, dict[str, tuple[float, float]]]:
    """The quality range of every image, for each metric.

    Only SSIMULACRA2 has a published scale, and the others depend heavily on the
    image, so their range is what the reference encoder scores at the SSIMULACRA2
    limits. All metrics then judge the same part of the curve, and every encoder
    gets the same range."""
    own: dict[str, list[Row]] = defaultdict(list)
    for r in rows:
        if r["impl"] == reference and not r["error"]:
            own[r["source_path"]].append(r)
    bands: dict[str, dict] = {metric: {} for metric in METRICS}
    for image, encodes in own.items():
        bands["ssimulacra2"][image] = limits
        for metric in METRICS[1:]:
            points = [(r["ssimulacra2"], _score(r, metric)) for r in encodes]
            low, high = (translate(points, limit) for limit in limits)
            if low is not None and high is not None and low < high:
                bands[metric][image] = (low, high)
    return bands


def sizes(
    rows: Sequence[Row],
    reference: str | None = OVERALL_REFERENCE,
) -> list[Row]:
    """Size of each lossy encoder against a reference at equal quality.

    ``reference=None`` compares each encoder with the usual one of its format."""
    formats = {r["impl"]: r["format"] for r in rows if r["type"] == "encode"}
    curves = {metric: _curves(rows, metric) for metric in METRICS}
    table = []
    ranges: dict[tuple, dict] = {}
    for encoder in sorted(curves["ssimulacra2"]):
        against = reference or FORMAT_REFERENCES[formats[encoder]]
        if against not in curves["ssimulacra2"]:
            raise ValueError(f"the reference {against} is not in this run")
        if encoder == against:
            continue
        for band, limits in BANDS.items():
            key = (against, band)
            if key not in ranges:
                ranges[key] = _band_per_image(rows, against, limits)
            found: dict[str, Comparison] = {
                m: compare(curves[m][encoder], curves[m][against], ranges[key][m])
                for m in judges(band)
            }
            row: Row = {
                "encoder": encoder,
                "format": formats[encoder],
                # A faster setting stands in for its encoder if that was not run.
                "series": "effort"
                if is_effort_series(encoder)
                and encoder.partition("@")[0] in curves["ssimulacra2"]
                else "main",
                "tuned_on": tuned_on(encoder),
                "against": against,
                "band": band,
                "verdict": verdict(found),
            }
            row["judged_by"] = ", ".join(judges(band))
            for metric in METRICS:
                # Empty where the metric is not used to judge.
                c = found.get(metric) or Comparison(None, None, None, 0, 0)
                row |= {
                    f"{metric}_percent": c.percent,
                    f"{metric}_low": c.low,
                    f"{metric}_high": c.high,
                    f"{metric}_images": f"{c.images_used}/{c.images_total}"
                    if metric in found
                    else None,
                }
            table.append(row)
    return table


_RD_VALUES = ("bpp", "ssimulacra2", "iw_ssim", "butteraugli", "psnr")


def rate_distortion(rows: Iterable[Row]) -> list[Row]:
    """The points of every size against quality curve: per photo, and averaged.

    The average (photo "all") is the plain mean over the photos at one setting. A
    setting that failed on any photo has none, or its photos would differ from
    those of the point next to it."""
    images = set()
    groups: dict[tuple, dict[str, Row]] = defaultdict(dict)
    for r in rows:
        if r["type"] == "encode" and not r["lossless"]:
            images.add(r["source_path"])
            if not r["error"]:
                key = (r["format"], r["impl"], r["label"])
                groups[key][r["source_path"]] = r
    points = []
    for (fmt, encoder, setting), done in groups.items():
        found = {Path(path).stem: [r] for path, r in done.items()}
        if set(done) == images:
            found["all"] = list(done.values())
        for photo, encodes in found.items():
            point = {
                "photo": photo,
                "format": fmt,
                "encoder": encoder,
                "setting": setting,
            }
            for name in _RD_VALUES:
                values = [r[name] for r in encodes]
                # PSNR is infinite, stored as None, if every pixel survived.
                point[name] = None if None in values else sum(values) / len(values)
            points.append(point)
    return sorted(points, key=lambda p: (p["photo"], p["encoder"], p["bpp"]))


def by_quality(rows: Sequence[Row]) -> list[Row]:
    """Size against the usual encoder of the format, at each SSIMULACRA2 score.

    A line averages the same images from end to end, those that both encoders cover
    over ``QUALITY_CORE``, and goes on for as long as they cover every one of them.
    Otherwise it could bend only because images dropped out."""
    formats = {r["impl"]: r["format"] for r in rows if r["type"] == "encode"}
    curves = _curves(rows, "ssimulacra2")
    table = []
    for encoder in sorted(curves):
        against = FORMAT_REFERENCES[formats[encoder]]
        if encoder == against or against not in curves or is_effort_series(encoder):
            continue
        pairs = []
        low, high = QUALITY_GRID[0], QUALITY_GRID[-1]
        images = curves[encoder].keys() | curves[against].keys()
        for image in curves[encoder].keys() & curves[against].keys():
            pair = (curves[encoder][image], curves[against][image])
            reach = [covered(curve) for curve in pair]
            if any(
                r is None or r[0] > QUALITY_CORE[0] or r[1] < QUALITY_CORE[1]
                for r in reach
            ):
                continue
            pairs.append(pair)
            low = max(low, *(r[0] for r in reach if r))
            high = min(high, *(r[1] for r in reach if r))
        if len(pairs) < MIN_IMAGES:
            continue
        scores = [q for q in QUALITY_GRID if low <= q <= high]
        ratios = []
        for pair in pairs:
            test, usual = (rates_at(curve, scores) for curve in pair)
            if test is None or usual is None:
                raise ValueError(f"{encoder}: a curve does not reach the shared range")
            ratios.append(test - usual)
        for score, value in zip(scores, sum(ratios) / len(ratios)):
            table.append(
                {
                    "encoder": encoder,
                    "format": formats[encoder],
                    "against": against,
                    "ssimulacra2": score,
                    "percent": 100 * (math.exp(value) - 1),
                    "images": f"{len(pairs)}/{len(images)}",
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
        if name["threads"] != "1":
            continue  # older runs also timed codecs on all cores
        megapixels = pixels[name["file"].split(".")[0]]
        key = (name["type"], name["format"], name["impl"], name["label"])
        groups[key].append((megapixels, result))
    table = []
    for (operation, fmt, impl, label), timed in sorted(groups.items()):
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
    """Size of each lossless setting, and whether its files really were lossless.

    Every file is decoded with the format's reference decoder and compared with the
    source, sample by sample. Sizes cover only the images that every setting
    finished, so all of them are compared on the same photos."""
    groups: dict[tuple, list[Row]] = defaultdict(list)
    for r in rows:
        if r["type"] == "encode" and r["lossless"]:
            groups[(r["impl"], r["format"], r["label"])].append(r)
    finished = {
        key: {r["source_path"]: r for r in tried if not r["error"]}
        for key, tried in groups.items()
    }
    complete = [set(done) for done in finished.values() if done]
    shared = set.intersection(*complete) if complete else set()
    table = []
    for key, tried in groups.items():
        done = finished[key]
        identical = sum(r["bit_exact"] is True for r in done.values())
        if len(done) < len(tried):
            verdict = "failed"
        else:
            verdict = "identical" if identical == len(done) else "pixels changed"
        kept = [done[i] for i in shared] if done else []
        pixels = sum(r["width"] * r["height"] for r in kept)
        table.append(
            {
                "encoder": key[0],
                "format": key[1],
                "setting": key[2],
                "verdict": verdict,
                "identical": f"{identical}/{len(tried)}",
                "bpp": 8 * sum(r["filesize"] for r in kept) / pixels
                if pixels
                else None,
                "images": f"{len(kept)}/{len(tried)}",
            }
        )
    return sorted(table, key=lambda r: (r["bpp"] is None, r["bpp"]))


def lossless_checks(rows: Iterable[Row]) -> list[Row]:
    """For each lossless encoder: did every file decode to the original pixels?"""
    groups: dict[tuple, list[Row]] = defaultdict(list)
    for r in rows:
        if r["type"] == "encode" and r["lossless"]:
            groups[(r["impl"], r["format"])].append(r)
    return [
        {
            "encoder": encoder,
            "format": fmt,
            "files": len(tried),
            "identical": sum(r["bit_exact"] is True for r in tried),
            "pixels_changed": sum(r["bit_exact"] is False for r in tried),
            "failed": sum(bool(r["error"]) for r in tried),
        }
        for (encoder, fmt), tried in sorted(groups.items())
    ]


def decoders(rows: Iterable[Row]) -> list[Row]:
    """Whether each decoder gives the pixels it should.

    Files made without loss are compared with the original photo, others with the
    output of the format's reference decoder. AVIF is judged before the conversion
    to RGB, which its standard leaves open."""
    groups: dict[tuple, list[Row]] = defaultdict(list)
    for r in rows:
        if r["type"] == "decode" and r["format"]:
            groups[(r["impl"], r["format"], r["metric_basis"])].append(r)
    table = []
    for (decoder, fmt, basis), tried in sorted(groups.items()):
        by_planes = decode_judged_on_planes(fmt, basis)
        # Runs before December 2026 did not look at the planes.
        checked = not by_planes or any(r.get("planes_exact") is not None for r in tried)
        exact = [r.get("planes_exact" if by_planes else "bit_exact") for r in tried]
        failed = sum(bool(r["error"]) for r in tried)
        if failed:
            verdict = "failed"
        elif not checked:
            verdict = "not checked"
        elif all(e is True for e in exact):
            verdict = "exact"
        elif decode_approx_expected(fmt, basis):
            verdict = "differs, as the format allows"
        else:
            verdict = "wrong pixels"
        differences = [
            0 if r["bit_exact"] else r.get("rgb_max_diff")
            for r in tried
            if not r["error"]
        ]
        psnr = [r["psnr"] for r in tried if r["psnr"] is not None]
        table.append(
            {
                "decoder": decoder,
                "format": fmt,
                "input": "lossless" if basis == "source" else "lossy",
                "verdict": verdict,
                "exact": f"{sum(e is True for e in exact)}/{len(tried)}"
                if checked
                else None,
                "largest_rgb_difference": None
                if None in differences
                else max((d for d in differences if d is not None), default=None),
                "lowest_psnr": min(psnr, default=None),
            }
        )
    return table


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
