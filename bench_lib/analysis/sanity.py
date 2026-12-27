"""Signs that a run measured something other than the codecs.

Checks only point; they never change or drop a result. An unexpected result can be
real, so each finding says what was seen and why that is suspicious."""

from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from statistics import median

from bench_lib.analysis import tables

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


def check(run: str | Path) -> list[str]:
    found = []
    rows = tables.load(run)
    failed = [r for r in rows if r["error"]]
    if failed:
        found.append(f"{len(failed)} of {len(rows)} quality measurements failed")
    inexact = sorted(
        {r["impl"] for r in rows if r["lossless"] and r["psnr"] is not None}
    )
    if inexact:
        found.append(f"lossless, but pixels changed: {', '.join(inexact)}")

    timed = tables.speed(run)
    if not timed:
        return [*found, "no speed measurements, so nothing about speed was checked"]
    one = {(r["codec"], r["setting"]): r for r in timed if r["threads"] == "one"}
    every = {(r["codec"], r["setting"]): r for r in timed if r["threads"] == "all"}

    unsteady, held_back = [], []
    for (codec, setting), r in one.items():
        if r["spread_percent"] > MAX_SPREAD:
            unsteady.append((r["spread_percent"], f"{codec} ({setting})"))
        other = every.get((codec, setting))
        if other and other["megapixels_per_second"] < 0.8 * r["megapixels_per_second"]:
            held_back.append(f"{codec} ({setting})")
    if unsteady:
        spread, worst = max(unsteady)
        found.append(
            f"{len(unsteady)} of {len(one)} timings vary by more than "
            f"{MAX_SPREAD:.0f}%, the worst being {worst} at {spread:.0f}%. Something "
            "else may have been running, so do not trust small differences in speed"
        )
    if held_back:
        found.append(f"slower with all cores than with one: {', '.join(held_back)}")

    empty = {
        r["operation"]: r["megapixels_per_second"]
        for r in one.values()
        if r["codec"].startswith("null-cpp")
    }
    groups = defaultdict(dict)
    instant = []
    for (codec, setting), r in one.items():
        if codec.startswith("null-"):
            continue
        floor = empty.get(r["operation"])
        if floor and r["megapixels_per_second"] > floor / NULL_MARGIN:
            instant.append(f"{codec} ({setting})")
        key = (r["operation"], r["format"])
        best = groups[key].get(codec, 0)
        groups[key][codec] = max(best, r["megapixels_per_second"])
    if instant:
        found.append(
            "nearly as fast as doing nothing, so their time is mostly the harness: "
            + ", ".join(instant)
        )
    for (operation, fmt), speeds in groups.items():
        typical = median(speeds.values())
        for codec, value in speeds.items():
            if value * OUTLIER < typical:
                found.append(
                    f"{codec}: {typical / value:.0f} times slower than is typical "
                    f"for {fmt} {operation}; check its build and settings"
                )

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
