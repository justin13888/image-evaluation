"""What to measure: the options of a run."""

from typing import Annotated, Literal, Optional

import tyro
from pydantic import BaseModel, Field, model_validator

from bench_lib.catalog.model import BenchmarkMode, ImageFormat


def select_sweep(sweep: list[str], steps: Optional[int]) -> list[str]:
    """Pick `steps` evenly-spaced values from `sweep` (always including the
    first and last). `None` keeps the full sweep; values >= len keep all."""
    if steps is None or steps >= len(sweep) or steps <= 0:
        return list(sweep)
    if steps == 1:
        return [sweep[0]]
    n = len(sweep)
    idx = sorted({round(i * (n - 1) / (steps - 1)) for i in range(steps)})
    return [sweep[i] for i in idx]


# Rigorous-timing breadth for the optional performance overlay. Every metric row
# already carries a one-pass *relative* time; this controls how much extra,
# isolated hyperfine timing is layered on top:
#   off    — none (relative times only);
#   anchor — one point per impl (its perf preset), the default;
#   all    — every operating point, across both thread modes.
PerfMode = Literal["off", "anchor", "all"]


_PERF_ARG = Annotated[
    PerfMode,
    tyro.conf.arg(aliases=["-p"]),
    Field(
        description="Rigorous (hyperfine) timing breadth layered on the sweep: "
        "'off' relative one-pass times only; 'anchor' rigorous timing at each "
        "impl's preset point; 'all' rigorous timing at every operating point."
    ),
]


# Secondary-knob coverage for the quality sweep. Selects which derived
# variant series (see `Variant` / `_expand_variants`) join the base encoders:
#   axis     — quality axis only (no extra series);
#   variants — quality axis + each impl's curated secondary variants (default);
#   all      — additionally the one-at-a-time expansion of every enum/bool knob.
ParamMode = Literal["axis", "variants", "all"]


_PARAMS_ARG = Annotated[
    ParamMode,
    tyro.conf.arg(aliases=["-P"]),
    Field(
        description="Secondary-knob coverage: 'axis' = quality axis only; "
        "'variants' = curated per-impl variants (default); 'all' = also a "
        "one-at-a-time expansion of every enum/bool knob (the demoted "
        "chroma/progressive/etc. variants live here). Shortcut: --full == "
        "--params all."
    ),
]


class BaseArgs(BaseModel):
    """Options shared by every sweep run."""

    formats: Annotated[
        list[ImageFormat],
        tyro.conf.EnumChoicesFromValues,
        tyro.conf.arg(aliases=["-f"]),
        Field(description="List of formats to test."),
    ] = list(ImageFormat)
    dataset: Annotated[
        str,
        tyro.conf.arg(aliases=["-d"]),
        Field(description="Dataset to benchmark (see `./bench dataset list`)"),
    ] = "test"
    sample: Annotated[
        Optional[int],
        Field(
            description="Limit the maximum number of files from dataset to sample randomly"
        ),
    ] = None
    quick: Annotated[
        bool,
        tyro.conf.FlagCreatePairsOff,
        Field(
            description="Fewer points: 5 or 6 quality settings per lossy encoder, one "
            "effort per lossless one, one input per decoder, and no faster or "
            "slower variants of an encoder"
        ),
    ] = False
    skip_build: Annotated[
        bool, tyro.conf.FlagCreatePairsOff, Field(description="Skip compilation step")
    ] = False
    debug: Annotated[
        bool,
        tyro.conf.FlagCreatePairsOff,
        Field(description="Enable debug mode (more verbose output)"),
    ] = False


class RunArgs(BaseArgs):
    """Unified benchmark: sweep every encoder's quality/effort axis (and every
    decoder across the same axis of reference-encoded inputs), scoring quality at
    each operating point — encoders by IQA vs the source, decoders by PSNR vs the
    golden/reference decoder — and recording each point's one-pass relative time.
    Rigorous performance timing is an optional overlay selected by ``--perf``."""

    mode: Annotated[
        BenchmarkMode,
        tyro.conf.EnumChoicesFromValues,
        tyro.conf.arg(aliases=["-m"]),
        Field(description="Implementation-type filter (encode/decode; default both)"),
    ] = BenchmarkMode.BOTH
    perf: _PERF_ARG = "anchor"
    perf_images: Annotated[
        int,
        Field(
            description="Source images the rigorous timing overlay covers (spread "
            "across the size range). The quality sweep always covers the full "
            "--sample; timing is content-light at fixed resolution, so a handful of "
            "images stays statistically significant (each re-run ~10x) while bounding "
            "cost — the lever that keeps a full clic2025 run tractable. 0 = all "
            "sampled images."
        ),
    ] = 5
    params: _PARAMS_ARG = "variants"
    full: Annotated[
        bool,
        tyro.conf.FlagCreatePairsOff,
        Field(
            description="Run every variant: shorthand for --params all (base + "
            "curated + the one-at-a-time expansion of every enum/bool knob). "
            "Restores the demoted chroma / progressive / integer-quality / "
            "PNG-filter series the lean default omits. Overrides --params."
        ),
    ] = False
    quality_steps: Annotated[
        Optional[int],
        tyro.conf.arg(aliases=["-q"]),
        Field(
            description="Number of quality-axis points per impl (evenly sampled from "
            "the full sweep). Default: every declared point."
        ),
    ] = None
    decode_steps: Annotated[
        Optional[int],
        tyro.conf.arg(aliases=["-D"]),
        Field(
            description="Number of decoder operating points (input bitrates) per "
            "format, sampled from the reference encoder's sweep — decoupled from "
            "--quality-steps. Decode cost/fidelity is ~flat across bitrate, so a few "
            "points suffice; default 3. Use 0 for the full encoder axis."
        ),
    ] = 3
    codec_timeout: Annotated[
        float,
        Field(
            description="Wall-clock ceiling (seconds) for a single codec, reference "
            "encode/decode or iqa-cli invocation in the metric pass. A wedged binary "
            "fails its row instead of stalling a worker forever. Default 1800; use 0 "
            "to disable."
        ),
    ] = 1800.0
    iterations: Annotated[
        int,
        tyro.conf.arg(aliases=["-i"]),
        Field(description="Most passes per timed process; slow codecs get fewer"),
    ] = 10
    jobs: Annotated[
        Optional[int],
        tyro.conf.arg(aliases=["-j"]),
        Field(
            description="Parallel scoring workers (default: physical core count). Each "
            "encode/decode runs single-threaded; peak memory scales with this."
        ),
    ] = None
    output: Annotated[
        Optional[str],
        Field(
            description="Run directory. Give one that exists to continue it: "
            "finished measurements are kept. Default: a new one in results/."
        ),
    ] = None
    shard: Annotated[
        str,
        Field(
            description="Do only part of the quality sweep, e.g. 2/8. Start all "
            "parts with the same options and --output."
        ),
    ] = "1/1"
    keep_temp: Annotated[
        bool,
        tyro.conf.FlagCreatePairsOff,
        Field(
            description="Keep each task's encoded/decoded temp files (and the staging "
            "dir) for inspection. Default off: temp files are deleted as each task is "
            "scored, bounding peak disk use on large sweeps."
        ),
    ] = False
    pin_cores: Annotated[
        bool,
        Field(
            description="Pin benchmarks to specific CPU cores for reproducible timing "
            "(default on, Linux/taskset). The parallel pool runs on physical cores 1..N-1 "
            "(core 0 reserved for the OS/IO), each quality-pass task pinned to one core; the "
            "rigorous single-threaded timing is fixed to one dedicated core. --no-pin-cores "
            "disables it."
        ),
    ] = True
    measure_memory: Annotated[
        bool,
        Field(description="Also measure peak memory of everything that is timed"),
    ] = True
    scaling: Annotated[
        bool,
        tyro.conf.FlagCreatePairsOff,
        Field(
            description="Add a scaling suite: time encode/decode vs pixel count on a "
            "downscaled resolution ladder and fit a per-codec exponent (time ∝ "
            "pixels^k), exposing super-linear codecs (e.g. AVIF) vs linear (JPEG)."
        ),
    ] = False
    scaling_images: Annotated[
        int,
        Field(
            description="Number of (largest) source images downscaled for the scaling "
            "ladder."
        ),
    ] = 3
    scaling_ladder: Annotated[
        Optional[list[float]],
        Field(
            description="Megapixel rungs for the scaling ladder (downscale-only). "
            "Default: 0.25 0.5 1 2."
        ),
    ] = None
    effort: Annotated[
        bool,
        tyro.conf.FlagCreatePairsOff,
        Field(
            description="Add an effort/speed suite: sweep each lossy codec's pinned "
            "effort knob (AVIF speed, JXL effort, WebP method) at fixed quality and "
            "record the time/size/quality tradeoff. Off by default."
        ),
    ] = False
    effort_images: Annotated[
        int,
        Field(
            description="Number of (largest) source images used for the effort suite "
            "(downscaled to ~1 MP)."
        ),
    ] = 4

    @model_validator(mode="after")
    def _apply_presets(self) -> "RunArgs":
        """``--full`` means ``--params all`` and wins over an explicit ``--params``."""
        if self.full:
            self.params = "all"
        return self
