"""Every number we publish comes from one of these tables.

The CLI, the site and the blog figures all read them, so they cannot disagree.
Rows are plain dictionaries: easy to write as CSV and easy to check by hand."""

import csv
import io
import json
import math
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any, Literal

from bench_lib.analysis.bdrate import (
    MIN_IMAGES,
    Comparison,
    compare,
    covered,
    rates_at,
    translate,
    verdict,
)
from bench_lib.analysis.columns import (
    CodecRow,
    DecoderRow,
    LosslessCheck,
    LosslessRow,
    QualityPoint,
    RdPoint,
    ResultRow,
    SizeRow,
    SpeedRow,
)
from bench_lib.catalog.model import ImageFormat
from bench_lib.catalog.references import (
    USUAL_ENCODERS,
    decode_approx_expected,
    decode_judged_on_planes,
)
from bench_lib.catalog.registry import CODECS, tuned_on
from bench_lib.execution.rundir import RunDir, read_lines
from bench_lib.execution.task import Row, typed
from bench_lib.study.model import Study

# What most software already uses, so "how much would I save by switching?" has
# one meaning everywhere.
OVERALL_REFERENCE = USUAL_ENCODERS[ImageFormat.JPEG]
TOO_SLOW = "over the time limit"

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


def load(run: str | Path, unfinished: bool = False) -> list[Row]:
    """Every measurement of quality and size, in the order of the study."""
    folder = RunDir(run)
    folder.manifest()
    done, total = folder.progress()
    if done < total and not unfinished:
        raise ValueError(f"{run} has only {done} of {total} measurements")
    return folder.rows()


def study_of(run: str | Path) -> Study:
    return Study.load(Path(run) / "study.json")


def _photo(row: Mapping[str, Any]) -> str:
    return Path(row["source_path"]).stem


def results(rows: Iterable[Row]) -> list[ResultRow]:
    """One line per encode. Those without a result stay, with the reason."""
    return [
        {
            "encoder": r["series"],
            "format": r["format"],
            "setting": r["label"],
            "settings": ", ".join(f"{k}={v}" for k, v in r["settings"].items()),
            "photo": _photo(r),
            "megapixels": r["megapixels"],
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


def _score(row: Mapping[str, Any], metric: str) -> float:
    """A metric's value, turned around if needed so that higher is better."""
    return -row[metric] if metric in _LOWER_IS_BETTER else row[metric]


def _curves(rows: Iterable[Row], metric: str) -> dict[str, dict[str, list]]:
    curves: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(list))
    for r in rows:
        if r["type"] == "encode" and not r["lossless"] and not r["error"]:
            curves[r["series"]][r["source_path"]].append((r["bpp"], _score(r, metric)))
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
        if r["series"] == reference and not r["error"]:
            own[r["source_path"]].append(r)
    bands: dict[str, dict] = {metric: {} for metric in METRICS}
    for image, encodes in own.items():
        bands["ssimulacra2"][image] = limits
        for metric in METRICS[1:]:
            points = [(_score(r, "ssimulacra2"), _score(r, metric)) for r in encodes]
            low, high = (translate(points, limit) for limit in limits)
            if low is not None and high is not None and low < high:
                bands[metric][image] = (low, high)
    return bands


def sizes(
    rows: Sequence[Row], reference: str | None = OVERALL_REFERENCE
) -> list[SizeRow]:
    """Size of each lossy encoder against a reference at equal quality.

    ``reference=None`` compares each encoder with the usual one of its format."""
    lossy = [r for r in rows if r["type"] == "encode" and not r["lossless"]]
    curves = {metric: _curves(rows, metric) for metric in METRICS}
    tried: dict[str, list[Row]] = defaultdict(list)
    for r in lossy:
        tried[r["series"]].append(r)
    table: list[SizeRow] = []
    ranges: dict[tuple, dict] = {}
    for encoder, encodes in sorted(tried.items()):
        first = encodes[0]
        against = reference or USUAL_ENCODERS[ImageFormat(first["format"])]
        if against not in tried:
            raise ValueError(f"the reference {against} is not in this run")
        if encoder == against:
            continue
        slow = sum(r["slow"] for r in encodes)
        claim = tuned_on(first["codec"], first["settings"])
        for band, limits in BANDS.items():
            key = (against, band)
            if key not in ranges:
                ranges[key] = _band_per_image(rows, against, limits)
            found = {
                m: compare(curves[m][encoder], curves[m][against], ranges[key][m])
                for m in judges(band)
            }
            says = verdict(found)
            if says == "too few images" and slow:
                says = TOO_SLOW
            row: dict[str, Any] = {
                "encoder": encoder,
                "format": first["format"],
                "role": first["role"],
                "tuned_on": claim.metric if claim else "nothing stated",
                "against": against,
                "band": band,
                "verdict": says,
                "over_limit": f"{slow}/{len(encodes)}",
                "judged_by": ", ".join(judges(band)),
            }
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
            table.append(typed(SizeRow, row))
    return table


_RD_VALUES = ("bpp", "ssimulacra2", "iw_ssim", "butteraugli", "psnr")


def rate_distortion(rows: Iterable[Row]) -> list[RdPoint]:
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
                key = (r["format"], r["series"], r["label"])
                groups[key][r["source_path"]] = r
    points: list[RdPoint] = []
    for (fmt, encoder, setting), done in groups.items():
        found = {Path(path).stem: [r] for path, r in done.items()}
        if set(done) == images:
            found["all"] = list(done.values())
        for photo, encodes in found.items():
            point: dict[str, Any] = {
                "photo": photo,
                "format": fmt,
                "encoder": encoder,
                "setting": setting,
            }
            for name in _RD_VALUES:
                values = [v for r in encodes if isinstance(v := r[name], float)]
                # PSNR is infinite, stored as None, if every pixel survived.
                whole = len(values) == len(encodes)
                point[name] = sum(values) / len(values) if whole else None
            points.append(typed(RdPoint, point))
    return sorted(points, key=lambda p: (p["photo"], p["encoder"], p["bpp"]))


def by_quality(rows: Sequence[Row]) -> list[QualityPoint]:
    """Size against the usual encoder of the format, at each SSIMULACRA2 score.

    A line averages the same images from end to end, those that both encoders cover
    over ``QUALITY_CORE``, and goes on for as long as they cover every one of them.
    Otherwise it could bend only because images dropped out."""
    formats = {r["series"]: r["format"] for r in rows if r["type"] == "encode"}
    speeds = {r["series"] for r in rows if r["role"] == "speed"}
    curves = _curves(rows, "ssimulacra2")
    table: list[QualityPoint] = []
    for encoder in sorted(curves.keys() - speeds):
        against = USUAL_ENCODERS[ImageFormat(formats[encoder])]
        if encoder == against or against not in curves:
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


def speed(run: str | Path) -> list[SpeedRow]:
    """Speed and memory of everything timed under controlled conditions.

    Output is discarded, so writing files is not timed. Starting the process and
    reading the input once are, spread over many passes; the null codecs show how
    little that is. A codec that did not finish every photo has no speed: that of the
    others would not be comparable."""
    folder = Path(run) / "timing"
    timed = {t["name"]: t for t in read_lines(folder / "times.jsonl")}
    peaks = {m["name"]: m["peak_rss_kb"] for m in read_lines(folder / "memory.jsonl")}
    measured = {
        (r["series"], r["label"], r["source_path"]): r for r in RunDir(run).rows()
    }
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for t in timed.values():
        groups[t["type"], t["format"] or "null", t["series"], t["label"]].append(t)
    table: list[SpeedRow] = []
    for (operation, fmt, series, label), found in sorted(groups.items()):
        done = [t for t in found if "mean" in t]
        whole = len(done) == len(found)
        rows = [measured.get((series, label, t["source_path"])) for t in found]
        over = any(r and r["slow"] for r in rows)
        used = [
            1024 * peaks[t["name"]] / (t["megapixels"] * 1e6)
            for t in done
            if peaks.get(t["name"])
        ]
        table.append(
            {
                "codec": series,
                "format": fmt,
                "operation": operation,
                "role": found[0]["role"],
                "lossless": rows[0]["lossless"] if rows[0] else None,
                "setting": label,
                "verdict": "timed" if whole else TOO_SLOW if over else "failed",
                "megapixels_per_second": sum(t["megapixels"] for t in done)
                / sum(t["mean"] for t in done)
                if whole
                else None,
                # The least steady photo: a mean of spreads would hide it.
                "spread_percent": max(
                    100 * (t["stddev"] or 0) / t["mean"] for t in done
                )
                if whole
                else None,
                "bytes_per_pixel": sum(used) / len(used) if used and whole else None,
                "images": f"{len(done)}/{len(found)}",
            }
        )
    return table


def _outcome(tried: Sequence[Row]) -> Literal["done", "failed", "over the time limit"]:
    if any(r["error"] and not r["slow"] for r in tried):
        return "failed"
    return TOO_SLOW if any(r["slow"] for r in tried) else "done"


def lossless(rows: Iterable[Row]) -> list[LosslessRow]:
    """Size of each lossless setting, and whether its files really were lossless.

    Every file is decoded with the format's reference decoder and compared with the
    photo, sample by sample. Only settings that finished every photo have a size, so
    all of them are compared on the same ones."""
    groups: dict[tuple, list[Row]] = defaultdict(list)
    for r in rows:
        if r["type"] == "encode" and r["lossless"]:
            groups[(r["series"], r["format"], r["label"])].append(r)
    table: list[LosslessRow] = []
    for (encoder, fmt, setting), tried in groups.items():
        outcome = _outcome(tried)
        identical = sum(r["bit_exact"] is True for r in tried)
        done = [r for r in tried if not r["error"]]
        same = "identical" if identical == len(tried) else "pixels changed"
        table.append(
            {
                "encoder": encoder,
                "format": fmt,
                "setting": setting,
                "verdict": same if outcome == "done" else outcome,
                "identical": f"{identical}/{len(tried)}",
                "bpp": 8
                * sum(r["filesize"] or 0 for r in done)
                / sum((r["megapixels"] or 0) * 1e6 for r in done)
                if outcome == "done"
                else None,
                "images": f"{len(done)}/{len(tried)}",
            }
        )
    return sorted(table, key=lambda r: (r["bpp"] is None, r["bpp"]))


def lossless_checks(rows: Iterable[Row]) -> list[LosslessCheck]:
    """For each lossless encoder: did every file decode to the original pixels?"""
    groups: dict[tuple, list[Row]] = defaultdict(list)
    for r in rows:
        if r["type"] == "encode" and r["lossless"]:
            groups[(r["series"], r["format"])].append(r)
    return [
        {
            "encoder": encoder,
            "format": fmt,
            "files": sum(not r["slow"] for r in tried),
            "identical": sum(r["bit_exact"] is True for r in tried),
            "pixels_changed": sum(r["bit_exact"] is False for r in tried),
            "failed": sum(bool(r["error"]) and not r["slow"] for r in tried),
            "over_limit": sum(r["slow"] for r in tried),
        }
        for (encoder, fmt), tried in sorted(groups.items())
    ]


def decoders(rows: Iterable[Row]) -> list[DecoderRow]:
    """Whether each decoder gives the pixels it should.

    Files made without loss are compared with the original photo, others with the
    output of the format's reference decoder. AVIF is judged before the conversion
    to RGB, which its standard leaves open."""
    groups: dict[tuple, list[Row]] = defaultdict(list)
    for r in rows:
        if r["type"] == "decode":
            groups[(r["series"], r["format"], r["lossless"])].append(r)
    table: list[DecoderRow] = []
    for (decoder, fmt, is_lossless), tried in sorted(groups.items()):
        basis = "source" if is_lossless else "golden"
        key = "planes_exact" if decode_judged_on_planes(fmt, basis) else "bit_exact"
        exact = sum(r[key] is True for r in tried)
        outcome = _outcome(tried)
        if outcome != "done":
            says = outcome
        elif exact == len(tried):
            says = "exact"
        elif decode_approx_expected(fmt, basis):
            says = "differs, as the format allows"
        else:
            says = "wrong pixels"
        done = [r for r in tried if not r["error"]]
        differences = [r["rgb_max_diff"] for r in done]
        table.append(
            {
                "decoder": decoder,
                "format": fmt,
                "input": "lossless" if is_lossless else "lossy",
                "verdict": says,
                "exact": f"{exact}/{len(tried)}",
                # None if a picture has another size.
                "largest_rgb_difference": None
                if None in differences
                else max((d for d in differences if d is not None), default=None),
                "lowest_psnr": min(
                    (r["psnr"] for r in done if r["psnr"] is not None), default=None
                ),
            }
        )
    return table


def codecs(study: Study, rows: Iterable[Row]) -> list[CodecRow]:
    """Everything the study measures, and how that went. What has no result is here
    too, so nothing can go missing without a word."""
    tried: dict[str, list[Row]] = defaultdict(list)
    for r in rows:
        tried[r["series"]].append(r)

    def row(name: str, codec: str, **more: Any) -> CodecRow:
        found = tried[name]
        known: dict[str, Any] = {
            "name": name,
            "codec": codec,
            "format": CODECS[codec].format,
            "operation": CODECS[codec].operation,
            "role": "usual",
            "lossless": None,
            "settings": "",
            "varies": "",
            "about": "",
            "source": "",
            "tuned_on": None,
            "tuned_on_source": None,
        }
        counts = {
            "measured": sum(not r["error"] for r in found),
            "over_limit": sum(r["slow"] for r in found),
            "failed": sum(bool(r["error"]) and not r["slow"] for r in found),
        }
        return typed(CodecRow, known | more | counts)

    table = []
    for s in study.encoders:
        claim = tuned_on(s.settings.codec, s.settings.params())
        settings = s.settings.params()
        varied = settings.pop(s.axis, None) if s.axis else None
        labels = [point.label.removeprefix(f"{s.axis}-") for point in s.points]
        table.append(
            row(
                s.name,
                s.settings.codec,
                role=s.role,
                lossless=s.lossless,
                settings=", ".join(f"{k}={v}" for k, v in settings.items()),
                varies=f"{s.axis}: {', '.join(labels)}" if varied else "",
                about=s.about,
                source=s.source,
                tuned_on=claim.metric if claim else None,
                tuned_on_source=claim.source if claim else None,
            )
        )
    return table + [row(name, name) for name in study.decoders]


Name = Literal["sizes", "lossless", "speed", "decoders", "codecs", "results"]


def make(
    run: str | Path,
    name: Name,
    against: str | None = OVERALL_REFERENCE,
    unfinished: bool = False,
) -> Sequence[Mapping[str, Any]]:
    """A table by name."""
    if name == "speed":
        return speed(run)
    rows = load(run, unfinished)
    if name == "sizes":
        return sizes(rows, against)
    if name == "codecs":
        return codecs(study_of(run), rows)
    return {"lossless": lossless, "decoders": decoders, "results": results}[name](rows)


def render(table: Sequence[Mapping[str, Any]], style: str) -> str:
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
