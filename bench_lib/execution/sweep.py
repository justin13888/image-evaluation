"""Turns the options of a run into a list of measurements."""

import os
from typing import Callable, Dict, Optional

from bench_lib.catalog.model import (
    BenchmarkMode,
    BenchmarkType,
    ImageFormat,
    Implementation,
    PPMImageFormat,
    TunableSchema,
)
from bench_lib.catalog.references import LOSSLESS_REFERENCE_ENCODERS, REFERENCE_ENCODERS
from bench_lib.catalog.registry import (
    IMPLEMENTATIONS,
    NULL_IMPLEMENTATIONS,
    find_implementation_by_name,
)
from bench_lib.catalog.schemas import (
    LOSSLESS_LABEL,
    is_effort_series,
    quality_label,
    schema_for,
)
from bench_lib.execution.build import build_project
from bench_lib.execution.inputs import get_decode_inputs, get_input_files
from bench_lib.execution.task import BenchList, BenchmarkTask
from bench_lib.study.options import RunArgs, select_sweep


def _types_for_mode(mode: BenchmarkMode) -> list[BenchmarkType]:
    """Implementation types selected by the ``--mode`` filter."""
    if mode == BenchmarkMode.ENCODE:
        return [BenchmarkType.ENCODE]
    if mode == BenchmarkMode.DECODE:
        return [BenchmarkType.DECODE]
    return [BenchmarkType.ENCODE, BenchmarkType.DECODE]


def _require_bin(impl: Implementation) -> None:
    if not os.path.exists(impl.bin):
        raise RuntimeError(f"Error: Binary not found: {impl.bin}")


def usual_label(schema: TunableSchema) -> str:
    """Label of an encoder's usual setting."""
    if schema.quality_axis is None:
        return LOSSLESS_LABEL if schema.lossless else "perf"
    return quality_label(schema.quality_axis, schema.perf_preset[schema.quality_axis])


def _encoder_points(
    schema: TunableSchema, steps: Optional[int], quick: bool = False
) -> list[tuple[Dict[str, str], str]]:
    """Settings ``(params, label)`` to measure for one encoder: ``steps`` values of
    its quality or effort knob, plus its usual setting, which is the one timed.

    A lossless encoder without a knob has one setting, and ``quick`` keeps only the
    usual one of the others. A lossy one without a knob has no curve to draw and is
    skipped."""
    axis = schema.quality_axis
    if quick and schema.lossless and axis is not None:
        return [(schema.perf_params(), usual_label(schema))]
    if axis is None:
        return [(schema.perf_params(), LOSSLESS_LABEL)] if schema.lossless else []
    values = select_sweep(schema.quality_sweep, steps)
    usual = schema.perf_preset[axis]
    if usual_label(schema) not in {quality_label(axis, v) for v in values}:
        # In order, so curves and tables read from one end to the other.
        if usual in schema.quality_sweep:
            values = [v for v in schema.quality_sweep if v in {*values, usual}]
        else:
            falling = float(values[0]) > float(values[-1])
            values = sorted([*values, usual], key=float, reverse=falling)
    return [(schema.quality_params(v), quality_label(axis, v)) for v in values]


# Minutes per photo at the usual setting; a quick run takes a faster one instead.
QUICK_SERIES = {"gamut-avif-encode": "gamut-avif-encode@effort-0"}


def _encoders_for(format: ImageFormat, args: RunArgs) -> list[Implementation]:
    """Encoders to sweep for `format`, filtered by the ``--params`` coverage mode.

    Secondary-knob variants are pre-expanded into ``IMPLEMENTATIONS`` by
    ``catalog.schemas._expand_variants`` and tagged via ``variant_kind`` (None = base,
    "curated", "oat"); here we just pick which kinds to include:
    ``axis`` → base only (no extra series); ``variants`` → base + curated
    (default); ``all`` → base + curated + the one-at-a-time expansion.
    ``--quick`` leaves out the series that differ only in speed."""
    allowed: set = {None}
    if args.params in ("variants", "all"):
        allowed.add("curated")
    if args.params == "all":
        allowed.add("oat")
    encoders = [
        impl
        for impl in IMPLEMENTATIONS
        if impl.format == format
        and impl.type == BenchmarkType.ENCODE
        and impl.variant_kind in allowed
    ]
    if not args.quick:
        return encoders
    names = [
        QUICK_SERIES.get(impl.name, impl.name)
        for impl in encoders
        if not is_effort_series(impl.name)
    ]
    return [impl for impl in IMPLEMENTATIONS if impl.name in names]


def build_sweep(format: ImageFormat, dataset: str, args: RunArgs) -> BenchList:
    """Construct the unified operating-point sweep for one format.

    Every task is built once with ``threads=1`` and ``discard_output=False`` so the
    metric pass can run it a single time and score the written output; its
    wall-clock is recorded as a relative time. The optional
    rigorous-timing overlay re-runs a selected subset under hyperfine (see ``run_timing_overlay``). Per implementation:

    - *lossy encoder* (a quality axis): one task per swept quality value — a
      rate-distortion curve;
    - *lossless encoder* with an effort knob (PNG, lossless JXL): one task per
      swept effort value — a size-vs-effort curve;
    - *lossless encoder* with no knob (spng, image-webp): a single point;
    - *decoder*: one task per swept input encoding (the format's reference encoder
      run at each quality level), so decode cost/fidelity trace input bitrate;
    - *null*: a single timing-only point (no format to score), used only by the
      rigorous-timing overlay.

    The ``--mode`` filter restricts to encoders and/or decoders. Null baselines
    are emitted for whichever direction(s) are selected.
    """
    types = _types_for_mode(args.mode)
    steps = args.quality_steps or (5 if args.quick else None)
    benches: BenchList = []

    def emit(
        impl: Implementation,
        params: Dict[str, str],
        label: str,
        input_file: str,
        source_file: str,
        input_lossless: bool = False,
    ) -> None:
        benches.append(
            BenchmarkTask(
                impl=impl,
                params=params,
                label=label,
                input_path=input_file,
                source_path=source_file,
                input_lossless=input_lossless,
                # One pass writes the output so size + IQA can be scored; its
                # wall-clock is the relative time. The timing overlay
                # clones these with discard + real iteration/thread counts.
                iterations=1,
                warmup=0,
                # Single-threaded: the metric pass runs many tasks concurrently
                # (one per physical core), so internal codec threads would only
                # oversubscribe. Output is thread-invariant.
                threads=1,
                discard_output=False,
                measure_memory=False,
                pin_cores=False,
            )
        )

    # --- Encoders: sweep the quality/effort axis (PPM in; scored vs source). ---
    # The encoder set includes secondary-knob variant series per the --params mode
    # (each a distinct base@tag impl reusing the base binary); decoders below are
    # deliberately left encoder-agnostic (reference-encoded at the preset point),
    # since a decoder cannot see which encoder knob produced its input.
    if BenchmarkType.ENCODE in types:
        encoders = _encoders_for(format, args)
        if encoders:
            enc_inputs = get_input_files(dataset, PPMImageFormat.PPM, args.sample)
            for impl in encoders:
                _require_bin(impl)
                for params, label in _encoder_points(
                    schema_for(impl.name), steps, args.quick
                ):
                    for input_file, source_file in enc_inputs:
                        emit(impl, params, label, input_file, source_file)

    # --- Decoders: sweep the input-encoding axis (scored vs the golden decoder). ---
    if BenchmarkType.DECODE in types:
        _build_decoder_sweep(format, dataset, args, steps, emit)

    # --- Null: a single timing-only baseline per selected direction. ---
    for impl in NULL_IMPLEMENTATIONS:
        if impl.type not in types:
            continue
        _require_bin(impl)
        input_format = (
            PPMImageFormat.PPM if impl.type == BenchmarkType.ENCODE else format
        )
        for input_file, source_file in get_input_files(
            dataset, input_format, args.sample
        ):
            emit(impl, {}, "perf", input_file, source_file)

    return benches


def _build_decoder_sweep(
    format: ImageFormat,
    dataset: str,
    args: RunArgs,
    steps: Optional[int],
    emit: Callable[..., None],
) -> None:
    """Emit decoder tasks across the same operating-point axis as the encoders.

    Decoders take no params, so the *input* is what varies: for a few operating
    points of the format's reference encoder, reference-encode the sources at that
    point and decode them. Decode cost and fidelity (PSNR vs the golden decoder,
    scored later) thus trace input bitrate. Because decode cost/fidelity is ~flat
    across bitrate, the point count is decoupled from the encoder's --quality-steps
    and set by --decode-steps (default a few; --quick → one; 0 → the full encoder
    axis). Knob-less reference encoders contribute a single point.

    Formats with both a lossy and a lossless mode (WebP, JXL) are swept against
    *both* their lossy (REFERENCE_ENCODERS) and lossless (LOSSLESS_REFERENCE_ENCODERS)
    reference encoders, so every decode path is exercised, not just the lossy one. The lossless path is additive: if its reference binary cannot be
    built it is skipped so the lossy sweep still runs."""
    decoders = [
        impl
        for impl in IMPLEMENTATIONS
        if impl.format == format
        and impl.type == BenchmarkType.DECODE
        and not impl.scoring_only
    ]
    if not decoders:
        return

    # Decoders don't sweep quality; their cost/fidelity is ~flat across input
    # bitrate, so only a few representative input encodings are needed — decoupled
    # from the encoder's --quality-steps. --quick collapses to one point;
    # --decode-steps 0 (or None) falls back to the encoder step count (full axis).
    dsteps = 1 if args.quick else (args.decode_steps or steps)

    ref_names: list[str] = []
    lossy_ref = REFERENCE_ENCODERS.get(format)
    if lossy_ref:
        ref_names.append(lossy_ref)
    lossless_ref = LOSSLESS_REFERENCE_ENCODERS.get(format)
    if lossless_ref and lossless_ref not in ref_names:
        ref_names.append(lossless_ref)
    if not ref_names:
        raise RuntimeError(f"No reference encoder defined for {format}")

    for ref_name in ref_names:
        ref_impl = find_implementation_by_name(ref_name)
        if not ref_impl:
            raise RuntimeError(f"Reference encoder {ref_name} not found")
        if not os.path.exists(ref_impl.bin):
            build_project(ref_impl)
        if not os.path.exists(ref_impl.bin):
            # Additive lossless path: skip so the lossy decode sweep still runs.
            print(f"Skipping decode inputs from {ref_name}: binary unavailable")
            continue

        # Mark the dedicated lossless reference's inputs as the lossless decode path, so the report separates it from the lossy path. Keyed on the
        # reference's identity, not its schema.lossless, so a lossless-only format
        # like PNG (whose sole reference is lossless) is not spuriously split.
        is_lossless_path = ref_name == lossless_ref
        schema = schema_for(ref_impl.name)
        points = _encoder_points(schema, dsteps)
        if args.quick:
            points = [p for p in points if p[1] == usual_label(schema)]
        points = points or [(schema.perf_params(), "perf")]

        for params, label in points:
            inputs = get_decode_inputs(
                dataset, format, ref_name, label, params, args.sample
            )
            for impl in decoders:
                _require_bin(impl)
                for input_file, source_file in inputs:
                    emit(
                        impl,
                        {},
                        label,
                        input_file,
                        source_file,
                        input_lossless=is_lossless_path,
                    )
