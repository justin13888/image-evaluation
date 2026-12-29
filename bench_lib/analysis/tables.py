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

from bench_lib.analysis.compare import (
    MIN_IMAGES,
    compare,
    covered,
    rates_at,
    verdict,
)
from bench_lib.analysis.columns import (
    CodecRow,
    DecoderRow,
    LosslessCheck,
    LosslessRow,
    Metric,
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

METRICS: tuple[Metric, ...] = ("ssimulacra2", "iw_ssim", "butteraugli")

# The exact scores at which sizes are compared, with their name if the metric's authors
# give one (SSIMULACRA2: vendor/libjxl/tools/ssimulacra2_main.cc). Each metric has its
# own. They are never translated into each other: at one SSIMULACRA2 score, encoders
# differ widely in IW-SSIM. Butteraugli is distance, so lower is better. Its authors
# call it reliable near 1, where a difference is barely noticeable.
SCORES: dict[Metric, dict[float, str]] = {
    "ssimulacra2": {
        30.0: "low",
        50.0: "medium",
        70.0: "high",
        80.0: "very high",
        85.0: "excellent",
    },
    "iw_ssim": {0.95: "", 0.97: "", 0.98: "", 0.99: ""},
    "butteraugli": {1.0: "", 0.5: ""},
}
# Size against quality is drawn wherever both encoders reach, and at least here.
QUALITY_CORE = (50.0, 80.0)
QUALITY_GRID = tuple(float(q) for q in range(-100, 100, 2))
_LOWER_IS_BETTER = {"butteraugli"}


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


def _score(value: float, metric: str) -> float:
    """A metric's value, turned around if needed so that higher is better."""
    return -value if metric in _LOWER_IS_BETTER else value


def _curves(
    rows: Iterable[Mapping[str, Any]], metric: Metric
) -> dict[str, dict[str, list]]:
    curves: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(list))
    for r in rows:
        if r["type"] == "encode" and not r["lossless"] and not r["error"]:
            curves[r["series"]][r["source_path"]].append(
                (r["bpp"], _score(r[metric], metric))
            )
    return curves


def sizes(
    rows: Sequence[Row], reference: str | None = OVERALL_REFERENCE
) -> list[SizeRow]:
    """Size of each lossy encoder against a reference, at each exact score of
    each metric.

    ``reference=None`` compares each encoder with the usual one of its format."""
    lossy = [r for r in rows if r["type"] == "encode" and not r["lossless"]]
    curves = {metric: _curves(rows, metric) for metric in METRICS}
    tried: dict[str, list[Row]] = defaultdict(list)
    for r in lossy:
        tried[r["series"]].append(r)
    table: list[SizeRow] = []
    for encoder, encodes in sorted(tried.items()):
        first = encodes[0]
        against = reference or USUAL_ENCODERS[ImageFormat(first["format"])]
        if against not in tried:
            raise ValueError(f"the reference {against} is not in this run")
        if encoder == against:
            continue
        slow = sum(r["slow"] for r in encodes)
        claim = tuned_on(first["codec"], first["settings"])
        for metric, scores in SCORES.items():
            own, other = curves[metric][encoder], curves[metric][against]
            for score in scores:
                found = compare(own, other, _score(score, metric))
                says = verdict(found)
                missed = found.images_used < found.images_total
                if says == "too few images" and slow and missed:
                    says = TOO_SLOW
                row = {
                    "encoder": encoder,
                    "format": first["format"],
                    "role": first["role"],
                    "tuned_on": claim.metric if claim else "nothing stated",
                    "against": against,
                    "metric": metric,
                    "score": score,
                    "verdict": says,
                    "percent": found.percent,
                    "low": found.low,
                    "high": found.high,
                    "images": f"{found.images_used}/{found.images_total}",
                    "over_limit": f"{slow}/{len(encodes)}",
                }
                table.append(typed(SizeRow, row))
    return table


def timings(run: str | Path) -> list[dict[str, Any]]:
    """The careful timings, one per codec, setting and photo."""
    lines = read_lines(Path(run) / "timing" / "times.jsonl")
    return list({line["name"]: line for line in lines}.values())


class _EncodeTimes:
    """How long each setting of an encoder takes. Only careful timings count: those
    taken while scoring share the machine with other work, and can be many times off."""

    def __init__(self, timed: Iterable[Mapping[str, Any]]):
        self._found: dict[tuple, dict[str, Mapping[str, Any]]] = defaultdict(dict)
        for t in timed:
            if t["type"] == "encode":
                self._found[t["series"], t["label"]][t["source_path"]] = t

    def of(
        self, series: str, label: str, photo: str | None = None
    ) -> tuple[float | None, int]:
        """Milliseconds per megapixel, and over how many photos. Nothing if one of
        them did not finish: the others would not be comparable."""
        found = self._found[series, label]
        used = [t for path, t in found.items() if photo in (None, path)]
        if not used or any("mean" not in t for t in used):
            return None, 0
        pixels = sum(t["megapixels"] for t in used)
        return 1000 * sum(t["mean"] for t in used) / pixels, len(used)


_RD_VALUES = ("bpp", "ssimulacra2", "iw_ssim", "butteraugli", "psnr")


def rate_distortion(
    rows: Iterable[Row], timed: Iterable[Mapping[str, Any]] = ()
) -> list[RdPoint]:
    """The points of every size against quality curve: per photo, and averaged.

    The average (photo "all") is the plain mean over the photos at one setting. A
    setting that failed on any photo has none, or its photos would differ from
    those of the point next to it.

    ``timed`` gives the points their encoding time. Often fewer photos are timed than
    scored, so the average says how many."""
    times = _EncodeTimes(timed)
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
        found: dict[str | None, list[Row]] = {path: [r] for path, r in done.items()}
        if set(done) == images:
            found[None] = list(done.values())
        for path, encodes in found.items():
            taken, count = times.of(encoder, setting, path)
            point: dict[str, Any] = {
                "photo": Path(path).stem if path else "all",
                "format": fmt,
                "encoder": encoder,
                "setting": setting,
                "ms_per_megapixel": taken,
                "timed_images": f"{count}/{len(encodes)}",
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
    study = study_of(run)
    usual = {(s.name, s.usual.label) for s in study.encoders}
    usual |= {
        (name, given.made_by.usual.label)
        for given in study.inputs
        for name in study.decoders
    }
    peaks = {m["name"]: m["peak_rss_kb"] for m in read_lines(folder / "memory.jsonl")}
    measured = {
        (r["series"], r["label"], r["source_path"]): r for r in RunDir(run).rows()
    }
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for t in timings(run):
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
                "usual": fmt == "null" or (series, label) in usual,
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


def lossless(
    rows: Iterable[Row], timed: Iterable[Mapping[str, Any]] = ()
) -> list[LosslessRow]:
    """Size of each lossless setting, and whether its files really were lossless.

    Every file is decoded with the format's reference decoder and compared with the
    photo, sample by sample. Only settings that finished every photo have a size, so
    all of them are compared on the same ones."""
    times = _EncodeTimes(timed)
    groups: dict[tuple, list[Row]] = defaultdict(list)
    for r in rows:
        if r["type"] == "encode" and r["lossless"]:
            groups[(r["series"], r["format"], r["label"])].append(r)
    table: list[LosslessRow] = []
    for (encoder, fmt, setting), tried in groups.items():
        outcome = _outcome(tried)
        identical = sum(r["bit_exact"] is True for r in tried)
        done = [r for r in tried if not r["error"]]
        taken, count = times.of(encoder, setting)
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
                "ms_per_megapixel": taken if outcome == "done" else None,
                "timed_images": f"{count}/{len(tried)}",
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
    if name == "lossless":
        return lossless(rows, timings(run))
    return {"decoders": decoders, "results": results}[name](rows)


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
