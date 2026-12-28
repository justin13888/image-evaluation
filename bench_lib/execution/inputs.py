"""The files codecs are given: photos as PPM, and encoded files for decoders."""

import os
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Callable, Dict, Optional

from bench_lib.catalog.model import (
    FORMAT_EXT_MAP,
    ImageFormat,
    ImageFormats,
    Implementation,
    PPMImageFormat,
)
from bench_lib.catalog.references import REFERENCE_ENCODERS
from bench_lib.catalog.registry import find_implementation_by_name
from bench_lib.catalog.schemas import schema_for
from bench_lib.datasets import registry
from bench_lib.execution.build import build_project
from bench_lib.execution.workers import resolve_jobs
from bench_lib.imageprep import cached_encode, cached_ppm

# Cache input file list for re-use
INPUT_FILES_CACHE: Dict[
    tuple[str, ImageFormats, Optional[int]],
    Sequence[tuple[str, str]],
] = {}


def _generate_intermediates_parallel(
    fn: Callable[[str], tuple[str, str]], items: Sequence[str]
) -> list[tuple[str, str]]:
    """Map ``fn`` over ``items`` across a thread pool, preserving input order.

    Used to pre-generate reference inputs (the cached per-image PPM conversion +
    reference encode). Those are independent per image and **never timed**, so
    running them concurrently — each child subprocess pinned to a single thread
    (see ``single_thread_env`` and the ``--threads 1`` the callers pass) —
    saturates the CPU without the jobs×all-cores oversubscription a parallel
    all-core encode would cause. Decode inputs are scored against the golden
    decoder of the *same* file, so the thread count cannot shift any reported
    metric. The reference binary must already be built (callers build it up
    front) so no worker triggers a cargo build that would race the target dir
    (cf. ``_ensure_reference_decoders``). Re-raises the first worker error,
    matching the serial path's fail-closed behaviour."""
    if not items:
        return []
    workers = resolve_jobs(None, len(items))
    results: list[tuple[str, str]] = [("", "")] * len(items)
    with ThreadPoolExecutor(max_workers=workers) as executor:
        future_to_idx = {executor.submit(fn, item): i for i, item in enumerate(items)}
        for future in as_completed(future_to_idx):
            results[future_to_idx[future]] = future.result()
    return results


def get_input_files(
    dataset_name: str,
    format: ImageFormats,
    limit: Optional[int] = None,
) -> Sequence[tuple[str, str]]:
    """
    Get list of input files for a given dataset, benchmark type.

    Returns a sequence of (input_path, source_path) tuples, where:
    - input_path: Path to the input file for the benchmark.
    - source_path: Path to the canonical PPM, which quality is measured against.
      Not the original file: its colour profile and orientation have been applied
      to the PPM, and the metrics tool would ignore them.

    Pre-generates input files for benchmark type if necessary. Decode inputs are
    produced by encoding each source with the format's reference encoder at that
    encoder's fixed performance preset (one file per source per format).
    """

    if (dataset_name, format, limit) in INPUT_FILES_CACHE:
        return INPUT_FILES_CACHE[(dataset_name, format, limit)]

    dataset_files = registry.files(dataset_name, sample=limit)

    target_ext = FORMAT_EXT_MAP[format]

    # Resolve + build the reference encoder once up front (only needed when the
    # dataset must be transcoded into a non-PPM target). Building it inside the
    # worker pool below would race cargo's target dir — no cross-thread lock —
    # so we mirror _ensure_reference_decoders and prepare it serially here.
    ref_impl: Optional[Implementation] = None
    if format != PPMImageFormat.PPM:
        ref_impl_name = REFERENCE_ENCODERS.get(format)
        if not ref_impl_name:
            raise RuntimeError(f"No reference encoder defined for {format}")
        ref_impl = find_implementation_by_name(ref_impl_name)
        if not ref_impl:
            raise RuntimeError(f"Reference encoder {ref_impl_name} not found")
        if not os.path.exists(ref_impl.bin):
            build_project(ref_impl)

    def _prepare(f: str) -> tuple[str, str]:
        """Resolve one source into its (input_path, source_path), generating the
        cached intermediate if missing. Independent per image → safe to run in
        the pool (only reads/writes this image's own paths)."""
        if f.lower().endswith(f".{target_ext}"):
            # Dataset file already in required format.
            return (f, f)
        ppm = _source_to_ppm(f)
        if ref_impl is None:
            return (ppm, ppm)
        name = f"{os.path.splitext(os.path.basename(f))[0]}.{target_ext}"
        params = schema_for(ref_impl.name).perf_params()
        return (cached_encode(ref_impl.bin, ppm, params, name), ppm)

    input_files = _generate_intermediates_parallel(_prepare, dataset_files)

    # Verify all input files exist
    missing = [f_path for f_path, _ in input_files if not os.path.exists(f_path)]
    if missing:
        raise RuntimeError(
            f"Some input files not found {len(missing)} for '{dataset_name}': {','.join(missing[:5])}"
        )

    INPUT_FILES_CACHE[(dataset_name, format, limit)] = input_files
    return input_files


def _source_to_ppm(f: str) -> str:
    """The canonical full-resolution PPM for source `f`."""
    if f.lower().endswith(".ppm"):
        return f
    return cached_ppm(f)


# Decode inputs are reference-encoded once per (dataset, format, reference encoder,
# operating point).
DECODE_INPUTS_CACHE: Dict[
    tuple[str, ImageFormats, str, str, Optional[int]],
    Sequence[tuple[str, str]],
] = {}


def get_decode_inputs(
    dataset_name: str,
    format: ImageFormat,
    ref_name: str,
    label: str,
    params: Dict[str, str],
    limit: Optional[int] = None,
) -> Sequence[tuple[str, str]]:
    """Reference-encoded decode inputs for one operating point of the sweep.

    For each (sampled) source image, encode it with the `ref_name` reference encoder
    at `params` — the same quality/effort axis the encoder sweep uses — returning
    (encoded_path, source_ppm_path) pairs. `ref_name` is the format's lossy reference
    encoder, or its lossless one when generating the lossless decode path.
    The encoded file is named with the operating-point `label` so different quality
    levels never collide (the lossy and lossless references use distinct label axes,
    e.g. `quality-*` vs `method-*`), and the list is cached per (dataset, format,
    ref_name, label, limit).

    The decoder under test reads `encoded_path`; fidelity is scored against the
    format's golden decoder of the same input (not against the source), so
    `source_ppm_path` is returned only for reference/round-trip use."""
    key = (dataset_name, format, ref_name, label, limit)
    if key in DECODE_INPUTS_CACHE:
        return DECODE_INPUTS_CACHE[key]

    dataset_files = registry.files(dataset_name, sample=limit)

    ref_impl = find_implementation_by_name(ref_name)
    if not ref_impl:
        raise RuntimeError(f"Reference encoder {ref_name} not found")
    # Build the reference encoder once up front (the worker pool below must not
    # trigger a cargo build that would race the target dir).
    if not os.path.exists(ref_impl.bin):
        build_project(ref_impl)

    ext = FORMAT_EXT_MAP[format]

    def _prepare(f: str) -> tuple[str, str]:
        """Reference-encode one source at this operating point, returning
        (encoded_path, source_ppm_path). Independent per image → pool-safe.
        Single-threaded (--threads 1 + 1-thread env): never timed, and decoders
        are scored vs the golden decode of the same file, so the thread count
        cannot move any reported metric (see _generate_intermediates_parallel)."""
        ppm = _source_to_ppm(f)
        name = f"{os.path.splitext(os.path.basename(f))[0]}.{label}.{ext}"
        return (cached_encode(ref_impl.bin, ppm, params, name), ppm)

    inputs = _generate_intermediates_parallel(_prepare, dataset_files)

    DECODE_INPUTS_CACHE[key] = inputs
    return inputs
