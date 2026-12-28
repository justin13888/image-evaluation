"""Signs that a run measured something other than the codecs.

Checks only point; they never change or drop a result. An unexpected result can be
real, so each finding says what was seen and why that is suspicious."""

from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from statistics import median

from bench_lib.analysis import tables
from bench_lib.analysis.columns import SpeedRow
from bench_lib.execution.task import Row

# A steady machine repeats a timing within a few percent.
MAX_SPREAD = 5.0
# Closer to the empty benchmark than this, the harness itself is being timed.
NULL_MARGIN = 3.0
OUTLIER = 20.0


@dataclass(frozen=True)
class Expectation:
    """``faster`` should not be slower than ``slower`` by more than ``slack``."""

    faster: str
    slower: str
    slack: float
    source: str


# Only well documented orderings, with room to be wrong by a little.
EXPECTATIONS = (
    Expectation(
        "libjpeg-turbo-encode",
        "mozjpeg-encode",
        1.0,
        "mozjpeg calls itself considerably slower (README-mozilla.txt)",
    ),
    Expectation(
        "jpegli-encode",
        "mozjpeg-encode",
        1.2,
        "Google says its speed is comparable to libjpeg-turbo and mozjpeg "
        "(opensource.googleblog.com, April 2024)",
    ),
    Expectation(
        "libjpeg-turbo-encode",
        "libavif-encode",
        1.0,
        "AV1 searches far more ways to code each block than JPEG has",
    ),
    # A pair that caught two mistakes of ours: missing compiler flags and another
    # memory allocator for C++ inside Rust crates.
    Expectation("gamut-jxl-encode", "libjxl-encode", 1.25, "both run libjxl"),
    Expectation("libjxl-encode", "gamut-jxl-encode", 1.25, "both run libjxl"),
    Expectation(
        "dav1d-decode",
        "libgav1-decode",
        1.0,
        "dav1d aims for the highest speed possible (its README)",
    ),
)


def _lossless(rows: list[Row]) -> list[str]:
    """Files that should hold the exact photo, and did not."""
    changed = sorted(
        {r["series"] for r in rows if r["lossless"] and r["bit_exact"] is False}
    )
    return [f"lossless, but pixels changed: {', '.join(changed)}"] if changed else []


def _unsteady(timed: list[SpeedRow]) -> list[str]:
    shaky = [
        (r["spread_percent"], f"{r['codec']} ({r['setting']})")
        for r in timed
        if r["spread_percent"] is not None and r["spread_percent"] > MAX_SPREAD
    ]
    if not shaky:
        return []
    spread, worst = max(shaky)
    return [
        f"{len(shaky)} of {len(timed)} timings vary by more than {MAX_SPREAD:.0f}%, "
        f"the worst being {worst} at {spread:.0f}%. Something else may have been "
        "running, so do not trust small differences in speed"
    ]


def _speeds(timed: list[SpeedRow]) -> list[str]:
    """Codecs far from the others, or out of an order that is well known."""
    found, instant = [], []
    empty = {
        r["operation"]: r["megapixels_per_second"]
        for r in timed
        if r["codec"].startswith("null-cpp")
    }
    groups: dict[tuple, dict[str, float]] = defaultdict(dict)
    for r in timed:
        value = r["megapixels_per_second"]
        if value is None or r["codec"].startswith("null-"):
            continue
        floor = empty.get(r["operation"])
        if floor and value > floor / NULL_MARGIN:
            instant.append(f"{r['codec']} ({r['setting']})")
        group = groups[r["operation"], r["format"]]
        group[r["codec"]] = max(group.get(r["codec"], 0), value)
    if instant:
        found.append(
            "nearly as fast as doing nothing, so their time is mostly the harness: "
            + ", ".join(instant)
        )
    for (operation, fmt), speeds in groups.items():
        typical = median(speeds.values())
        found += [
            f"{codec}: {typical / value:.0f} times slower than is typical for {fmt} "
            f"{operation}; check its build and settings"
            for codec, value in speeds.items()
            if value * OUTLIER < typical
        ]
    fastest = {codec: v for speeds in groups.values() for codec, v in speeds.items()}
    for e in EXPECTATIONS:
        if e.faster in fastest and e.slower in fastest:
            ratio = fastest[e.slower] / fastest[e.faster]
            if ratio > e.slack:
                found.append(
                    f"{e.faster} is {ratio:.1f} times slower than {e.slower}, but "
                    f"{e.source}. Suspect our harness first"
                )
    return found


def check(run: str | Path) -> list[str]:
    rows, timed = tables.load(run), tables.speed(run)
    failed = [r for r in rows if r["error"] and not r["slow"]]
    found = [f"{len(failed)} of {len(rows)} measurements failed"] if failed else []
    return found + _lossless(rows) + _unsteady(timed) + _speeds(timed)
