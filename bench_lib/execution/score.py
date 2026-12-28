"""Runs each codec once and compares what comes out with what should."""

import hashlib
import json
import os
import queue
import re
import shlex
import shutil
import subprocess
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from typing import Callable, Dict, Optional, Set, TypedDict

import humanize
from colorama import Fore, Style
from PIL import Image as PILImage

from bench_lib.catalog.model import FORMAT_EXT_MAP, BenchmarkType
from bench_lib.catalog.references import (
    LOSSLESS_REFERENCE_ENCODERS,
    REFERENCE_DECODERS,
    REFERENCE_ENCODERS,
    decode_judged_on_planes,
)
from bench_lib.catalog.registry import find_implementation_by_name
from bench_lib.catalog.schemas import schema_for
from bench_lib.execution.build import build_project
from bench_lib.execution.task import BenchList, BenchmarkMetrics, BenchmarkTask
from bench_lib.execution.workers import pin_worker
from bench_lib.imageprep import codec_timeout, single_thread_env
from bench_lib.paths import PROJECT_ROOT

# iqa-cli: published Rust binary computing IQA metrics (SSIMULACRA2 + PSNR + SSIM
# + Butteraugli) via the iqa crate. Installed from crates.io into target/bin by
# build.install_iqa_cli (see `./bench compile`), no longer built from in-repo
# source.
IQA_CLI_BIN = os.path.join(PROJECT_ROOT, "target", "bin", "iqa-cli")


class _PointFields(TypedDict):
    label: str
    params: str
    quality_axis: str
    quality_value: str


def _task_metric_fields(task: BenchmarkTask) -> _PointFields:
    """Derive the operating-point metadata stored on a metric row: the label,
    the serialized params, and the swept quality knob name + value (empty for
    lossless/decode points)."""
    schema = schema_for(task.impl.name)
    axis = schema.quality_axis or ""
    return {
        "label": task.label,
        "params": ";".join(f"{k}={v}" for k, v in sorted(task.params.items())),
        "quality_axis": axis,
        "quality_value": task.params.get(axis, "") if axis else "",
    }


# Makes an AVIF decoder write its YCbCr planes instead of a PPM. Never passed
# when timing.
PLANES_ARGS = ["--param", "planes=true"]


def _decode_to_ppm(
    task: BenchmarkTask,
    encoded_path: str,
    ppm_path: str,
    env: Optional[Dict[str, str]] = None,
    planes: bool = False,
) -> None:
    """Decode an encoded output back to PPM using the format's reference decoder,
    so iqa-cli can compare raw pixels (iqa does not decode codec formats).

    `env` (when set) is passed to the decoder process; the suite uses it to pin
    the decode to a single thread. `--threads 1` is also forced so codecs whose
    thread pool keys off the flag rather than env (e.g. libavif) stay capped —
    both levers are needed to avoid oversubscription under the parallel pool.

    With `planes`, the decoder writes its YCbCr planes instead of a PPM."""
    # A variant may override the format's reference decoder when its output needs
    # a special decode to recover sRGB (e.g. XYB JPEGs -> jpegli-decode); fall back
    # to the one-trusted-decoder-per-format registry otherwise.
    ref_name = task.impl.scoring_decoder or REFERENCE_DECODERS.get(task.impl.format)
    if not ref_name:
        raise RuntimeError(f"No reference decoder defined for {task.impl.format}")
    ref_dec = find_implementation_by_name(ref_name)
    if not ref_dec:
        raise RuntimeError(f"Reference decoder {ref_name} not found")
    if not os.path.exists(ref_dec.bin):
        build_project(ref_dec)
    subprocess.run(
        [
            ref_dec.bin,
            "--input",
            encoded_path,
            "--output",
            ppm_path,
            "--iterations",
            "1",
            "--warmup",
            "0",
            "--threads",
            "1",
            *(PLANES_ARGS if planes else []),
        ],
        check=True,
        stderr=subprocess.PIPE,
        env=env,
        timeout=codec_timeout(),
    )


@dataclass
class GoldenCache:
    """Golden-reference decodes (PPMs, and YCbCr planes) shared across decoder tasks."""

    dir: str
    # What was decoded -> the published file.
    paths: Dict[str, str] = field(default_factory=dict)
    lock: threading.Lock = field(default_factory=threading.Lock)


def _new_golden_cache(temp_dir: str) -> GoldenCache:
    """Create the golden-decode cache rooted in a subdir of the metric staging dir
    (so it is freed with the staging dir, or kept under --keep-temp)."""
    golden_dir = os.path.join(temp_dir, "golden")
    os.makedirs(golden_dir, exist_ok=True)
    return GoldenCache(golden_dir)


def _golden_reference(
    task: BenchmarkTask,
    golden_cache: GoldenCache,
    env: Dict[str, str],
    identifier: str,
    planes: bool = False,
) -> str:
    """Return the golden-reference PPM (or, with ``planes``, the YCbCr planes) for
    a decoder task's input, decoding it at most once across all decoders that
    share that input.

    Every decoder of a format scores against the *same* golden decode of the
    *same* bitstream, so the result is identical regardless of which decoder
    asked for it — memoizing it turns N redundant reference decodes per
    (format, input) into one. The first task to see an input publishes the file
    atomically (decode into a private ``.part`` outside the lock, then
    ``os.replace`` onto the canonical path); later tasks reuse it. A rare race
    (two tasks for the same input in flight at once) just decodes twice and
    republishes identical bytes — correct, only mildly wasteful. The returned
    path is owned by the cache dir and freed with the staging dir, so it is
    NEVER added to a task's ``temp_files`` (that would let one decoder delete the
    file another still needs)."""
    ref_name = REFERENCE_DECODERS.get(task.impl.format)
    ext = "ycbcr" if planes else "ppm"
    key = f"{ref_name}\0{os.path.abspath(task.input_path)}\0{ext}"
    with golden_cache.lock:
        canonical = golden_cache.paths.get(key)
        published = canonical is not None and os.path.exists(canonical)
        if canonical is None:
            digest = hashlib.sha1(key.encode()).hexdigest()[:16]
            canonical = os.path.join(golden_cache.dir, f"{digest}.{ext}")
            golden_cache.paths[key] = canonical
    if published:
        return canonical
    part = f"{canonical}.{identifier}.part"
    _decode_to_ppm(task, task.input_path, part, env=env, planes=planes)
    os.replace(part, canonical)
    return canonical


IQA_METRICS = ("ssimulacra2", "iw-ssim", "butteraugli", "psnr")


# What iqa-cli gives an image compared with itself. PSNR is infinite.
IDENTICAL_SCORES: Dict[str, Optional[float]] = {
    "ssimulacra2": 100.0,
    "psnr": None,
    "iw_ssim": 1.0,
    "butteraugli": 0.0,
}


# iqa-cli frees and claims the same large buffers over and over. Keeping them saves
# a fifth of its time. Scores do not change.
_IQA_MEMORY = {"MALLOC_MMAP_MAX_": "0", "MALLOC_TRIM_THRESHOLD_": str(1 << 40)}


def _run_iqa(
    reference_path: str, distorted_path: str, env: Optional[Dict[str, str]] = None
) -> Dict[str, Optional[float]]:
    """Score two images with iqa-cli. Keys use underscores (``iw_ssim``).

    PSNR is None for identical images, where it is infinite. Any other missing
    score is an error: a placeholder number could be mistaken for a result."""
    res = subprocess.run(
        [IQA_CLI_BIN, "--reference", reference_path, "--distorted", distorted_path]
        + ["--metric", ",".join(IQA_METRICS), "--format", "json"],
        capture_output=True,
        text=True,
        check=True,
        env={**(env or os.environ), **_IQA_MEMORY},
        timeout=codec_timeout(),
    )
    data = json.loads(res.stdout)
    scores: Dict[str, Optional[float]] = {}
    for name in IQA_METRICS:
        value = data.get(name)
        if value is None and name != "psnr":
            raise RuntimeError(f"iqa-cli returned no {name} score")
        scores[name.replace("-", "_")] = None if value is None else float(value)
    return scores


def _decode_input_is_lossless(task: BenchmarkTask) -> bool:
    """Whether a decode task's input was produced by a *lossless* reference encoder
    — i.e. the source survives the encode intact, so the decoded pixels have the
    source as a true ground truth (and bit-exactness can be checked against it).

    The producing reference is the format's lossless reference when the task is on
    the dedicated lossless decode path, else the
    format's main reference encoder — which is itself lossless for a lossless-only
    format like PNG. Decoupled from the row's ``lossless`` flag so PNG (lossless,
    yet not split into a separate decode path) is still recognised."""
    if task.impl.type != BenchmarkType.DECODE or task.impl.format is None:
        return False
    ref_map = LOSSLESS_REFERENCE_ENCODERS if task.input_lossless else REFERENCE_ENCODERS
    ref_name = ref_map.get(task.impl.format)
    return bool(ref_name and schema_for(ref_name).lossless)


def _read_ppm_raster(path: str) -> Optional[tuple[int, int, bytes]]:
    """Read an image as ``(width, height, raw RGB bytes)`` for an exact pixel
    compare. Goes through PIL so PPM header quirks (comments, whitespace) are
    handled identically on both sides of the comparison; returns None if the file
    can't be read. P6 PPM carries no colour metadata, so the bytes are the stored
    samples verbatim."""
    try:
        with PILImage.open(path) as im:
            rgb = im.convert("RGB")
            return (rgb.width, rgb.height, rgb.tobytes())
    except Exception:
        return None


def _raster_bit_exact(
    reference_path: str, distorted_path: str
) -> tuple[Optional[bool], Optional[int], Optional[int], Optional[int]]:
    """Definitive byte-level bit-exactness of ``distorted`` vs ``reference`` (both
    8-bit RGB rasters), independent of iqa-cli/PSNR.

    Returns ``(bit_exact, first_diff_byte, diff_byte_count, max_diff)``, where
    ``max_diff`` is the largest difference in one sample. ``bit_exact`` is None
    (with None diagnostics) when either raster can't be read; differing
    dimensions count as not-exact, with no ``max_diff``. The exact-match path
    is a single C-level ``bytes`` compare (cheap); the per-byte diagnostic only
    runs on a mismatch."""
    ref = _read_ppm_raster(reference_path)
    dist = _read_ppm_raster(distorted_path)
    if ref is None or dist is None:
        return (None, None, None, None)
    (rw, rh, rb), (dw, dh, db) = ref, dist
    if (rw, rh) != (dw, dh) or len(rb) != len(db):
        return (False, 0, max(len(rb), len(db)), None)
    if rb == db:  # fast path: most rows are bit-exact
        return (True, None, 0, 0)
    # Mismatch is rare → vectorise the diagnostic instead of a Python byte loop.
    import numpy as np

    a = np.frombuffer(rb, dtype=np.uint8)
    b = np.frombuffer(db, dtype=np.uint8)
    diff = a != b
    max_diff = int(np.abs(a.astype(np.int16) - b.astype(np.int16)).max())
    return (False, int(np.argmax(diff)), int(diff.sum()), max_diff)


def _read_planes(path: str) -> tuple[bytes, bytes]:
    """Read a file an AVIF decoder wrote under ``PLANES_ARGS`` as ``(header,
    samples)``. See ``encode_ycbcr_planes`` in harness/cpp/avif_decode_impl.hpp
    for the format. Anything else raises: a binary built before the option
    existed ignores it and writes a PPM, which must not pass for planes."""
    with open(path, "rb") as f:
        header, _, samples = f.read().partition(b"\n")
    fields = re.fullmatch(rb"YCBCR (\d+) (\d+) (\d+) (420|422|444|400)", header)
    if not fields:
        raise RuntimeError(f"{path} holds no YCbCr planes; rebuild the decoders")
    width, height, depth = (int(v) for v in fields.groups()[:3])
    chroma_width, chroma_height = {
        b"420": ((width + 1) // 2, (height + 1) // 2),
        b"422": ((width + 1) // 2, height),
        b"444": (width, height),
        b"400": (0, 0),
    }[fields[4]]
    expected = width * height + 2 * chroma_width * chroma_height
    if len(samples) != expected * (2 if depth > 8 else 1):
        raise RuntimeError(f"{path} is truncated or has extra samples")
    return header, samples


def _planes_exact(
    reference_path: str, distorted_path: str
) -> tuple[bool, Optional[int]]:
    """Whether two decodes hold the same YCbCr planes, and how many samples
    differ (None when their size, depth or subsampling does)."""
    ref_header, ref = _read_planes(reference_path)
    header, samples = _read_planes(distorted_path)
    if header != ref_header:
        return (False, None)
    if samples == ref:
        return (True, 0)
    import numpy as np

    dtype = np.dtype("<u2" if int(header.split()[3]) > 8 else "u1")
    diff = np.frombuffer(ref, dtype=dtype) != np.frombuffer(samples, dtype=dtype)
    return (False, int(diff.sum()))


def _measure_one(
    task: BenchmarkTask,
    temp_dir: str,
    env: Dict[str, str],
    golden_cache: GoldenCache,
    keep_temp: bool = False,
) -> tuple[Optional[BenchmarkMetrics], str]:
    """Encode one task, decode + score it, and return its metric row alongside a
    preformatted status line.

    Runs inside a worker thread: it never raises and never prints, so the caller
    can print the returned line from the main thread and keep parallel output
    interleave-free. Every child process inherits `env`, which (with the tasks'
    `--threads 1`) pins it to a single thread. Returns (None, status) when the
    task has no format to measure (skipped).

    Unless `keep_temp` is set, the encoded output and decoded PPM this task writes
    are deleted as soon as it's scored — they're dead once the size + IQA numbers
    are recorded, and freeing them per task (rather than at end of sweep) bounds
    peak disk use to ~`max_workers` tasks' worth instead of the whole sweep's."""
    output_ext = task.output_ext()
    if task.impl.format is None or output_ext is None:
        return (
            None,
            f"{Fore.BLUE}Skipped {task.name()} (null format){Style.RESET_ALL}",
        )

    # Lossless encoders are flagged on every row so the report/summary
    # can route them to the compression-efficiency view and out of the RD analytics.
    # For a decode row the encoder schema is empty, so the flag instead marks that the
    # input came from a lossless reference encoder, separating the lossless
    # decode path from the lossy one.
    lossless = schema_for(task.impl.name).lossless or task.input_lossless

    # Temp files this task writes into the shared staging dir; removed in `finally`
    # (unless --keep-temp). Filenames carry a random suffix via identifier(), so
    # per-task deletion never races another worker.
    temp_files: list[str] = []
    try:
        identifier = task.identifier()
        format_ext_str = FORMAT_EXT_MAP[output_ext]
        output_path = os.path.join(temp_dir, f"{identifier}.{format_ext_str}")
        temp_files.append(output_path)

        # Run implementation once (no warmup) to get the output file. Force
        # discard=False so the binary writes a real file even though timing runs
        # are always compute-only (--discard). Output is captured (not inherited)
        # so concurrent encoders don't interleave on the console.
        start_time = time.perf_counter()
        subprocess.run(
            shlex.split(task.cmd(output_path, iterations=1, warmup=0, discard=False)),
            check=True,
            capture_output=True,
            text=True,
            env=env,
            timeout=codec_timeout(),
        )
        elapsed_time = time.perf_counter() - start_time

        # Verify implementation generated output
        if not os.path.exists(output_path):
            raise RuntimeError(
                f"Implementation {task.name()} was ran to collect metrics but "
                f"output file not found at: {output_path}"
            )

        # 1. File size. For an *encoder* the meaningful size is its encoded
        # output; for a *decoder* it is the encoded *input* it consumed (the
        # decoded PPM is raw and format-invariant), so bpp tracks input bitrate
        # either way and decode curves plot against the same axis as encode curves.
        size_path = (
            output_path if task.impl.type == BenchmarkType.ENCODE else task.input_path
        )
        filesize = os.path.getsize(size_path)
        if filesize == 0:
            raise RuntimeError(f"{size_path} is empty")

        # 2. Compute IQA via iqa-cli (from the iqa crate, which consumes raw pixels). The reference each row is
        # scored against:
        #   - Encoders: decode the encoded output with the format's reference
        #     decoder and score against the original source ("source" basis).
        #   - Lossless-input decoders (PNG always; WebP/JXL lossless path): the
        #     decoded pixels MUST equal the source, so score against the *source*
        #     ground truth ("source" basis) — the same path encoders use. This
        #     measures true correctness, not agreement with another decoder.
        #   - Lossy-input decoders (JPEG, AVIF, WebP/JXL lossy path): no source
        #     ground truth exists, so score against the *golden* (reference)
        #     decoder's PPM of the same input ("golden" basis), isolating decoder
        #     fidelity from the encoder loss both share. AVIF decoders are
        #     judged on their YCbCr planes instead (step 3); for them these
        #     scores only describe the conversion to RGB.
        decode_time_s: Optional[float] = None
        if task.impl.type == BenchmarkType.ENCODE:
            distorted_ppm = os.path.join(temp_dir, f"{identifier}_decoded.ppm")
            temp_files.append(distorted_ppm)
            # Time this single reference-decode: a real, drift-free decode cost for
            # this exact encoded output (relative/single-pass, like time_s).
            decode_start = time.perf_counter()
            _decode_to_ppm(task, output_path, distorted_ppm, env=env)
            decode_time_s = time.perf_counter() - decode_start
            reference_ppm = task.source_path
            metric_basis = "source"
        else:
            distorted_ppm = output_path
            if _decode_input_is_lossless(task):
                # Lossless round-trip: the source is the ground truth.
                reference_ppm = task.source_path
                metric_basis = "source"
            else:
                # Lossy: the golden PPM is shared across every decoder of this input
                # (memoized + atomically published), so it is owned by the golden
                # cache dir, not this task — do NOT add it to temp_files.
                reference_ppm = _golden_reference(task, golden_cache, env, identifier)
                metric_basis = "golden"

        # Definitive bit-exactness (independent of PSNR): a byte compare of the
        # produced raster against the reference it was scored against. Meaningful
        # for any decode row (does it reproduce its reference exactly?) and for a
        # lossless encoder's round-trip; not for a lossy encode (intentionally not
        # identical), where it stays None.
        bit_exact: Optional[bool] = None
        bit_exact_first_diff: Optional[int] = None
        bit_exact_diff_count: Optional[int] = None
        rgb_max_diff: Optional[int] = None
        if task.impl.type == BenchmarkType.DECODE or lossless:
            bit_exact, bit_exact_first_diff, bit_exact_diff_count, rgb_max_diff = (
                _raster_bit_exact(reference_ppm, distorted_ppm)
            )
        # Scoring takes far longer than any codec. Identical pixels have a perfect
        # score by definition.
        scores = (
            dict(IDENTICAL_SCORES)
            if bit_exact
            else _run_iqa(reference_ppm, distorted_ppm, env=env)
        )

        ssimulacra2 = scores["ssimulacra2"]
        if ssimulacra2 is None:
            raise RuntimeError("iqa-cli gave no SSIMULACRA2 score")

        # 3. Compare the YCbCr planes where those, not RGB, must be exact. Both
        # sides are separate decodes, so time_s above is unaffected.
        planes_exact: Optional[bool] = None
        planes_diff_count: Optional[int] = None
        judged_on_planes = task.impl.type == BenchmarkType.DECODE and (
            decode_judged_on_planes(task.impl.format.value, metric_basis)
        )
        if judged_on_planes:
            planes_path = os.path.join(temp_dir, f"{identifier}.ycbcr")
            temp_files.append(planes_path)
            subprocess.run(
                shlex.split(
                    task.cmd(planes_path, iterations=1, warmup=0, discard=False)
                )
                + PLANES_ARGS,
                check=True,
                capture_output=True,
                text=True,
                env=env,
                timeout=codec_timeout(),
            )
            planes_exact, planes_diff_count = _planes_exact(
                _golden_reference(task, golden_cache, env, identifier, planes=True),
                planes_path,
            )

        # 4. Get image dimensions from source file
        with PILImage.open(task.source_path) as img:
            width, height = img.size
        megapixels = (width * height) / 1_000_000
        bpp = (filesize * 8) / (width * height)

        psnr = scores["psnr"]
        psnr_str = f"{psnr:.2f}" if psnr is not None else "identical"
        # Surface a genuinely non-bit-exact lossless path right in the sweep log so
        # it's caught while running (drives the per-codec deep-fix), against the
        # basis it was scored on (source for lossless, golden for lossy decode).
        be_str = ""
        if judged_on_planes:
            if not planes_exact:
                what = (
                    "size, depth or subsampling differs"
                    if planes_diff_count is None
                    else f"{planes_diff_count} samples differ"
                )
                be_str = (
                    f" {Fore.YELLOW}[YCbCr NOT bit-exact vs golden: "
                    f"{what}]{Style.RESET_ALL}"
                )
            elif rgb_max_diff:
                be_str = f" [YCbCr bit-exact; RGB differs by up to {rgb_max_diff}]"
        elif bit_exact is False:
            be_str = (
                f" {Fore.YELLOW}[NOT bit-exact vs {metric_basis}: "
                f"{bit_exact_diff_count} bytes differ]{Style.RESET_ALL}"
            )
        status = (
            f"{Fore.GREEN}✓{Style.RESET_ALL} {task.name()} — "
            f"Size: {humanize.naturalsize(filesize, binary=True)}, "
            f"SSIMULACRA2: {ssimulacra2:.2f}, "
            f"IW-SSIM: {scores['iw_ssim']:.4f}, PSNR: {psnr_str}, "
            f"Butteraugli: {scores['butteraugli']:.3f}, bpp: {bpp:.3f} "
            f"(took {elapsed_time:.1f} s){be_str}"
        )

        metric = BenchmarkMetrics(
            name=task.name(),
            impl=task.impl.name,
            lang=task.impl.lang,
            build=task.impl.build,
            **_task_metric_fields(task),
            metric_basis=metric_basis,
            input_path=task.input_path,
            source_path=task.source_path,
            filesize=filesize,
            ssimulacra2=ssimulacra2,
            iw_ssim=scores["iw_ssim"],
            psnr=psnr,
            butteraugli=scores["butteraugli"],
            error=None,
            type=task.impl.type.value,
            format=task.impl.format.value,
            lossless=lossless,
            width=width,
            height=height,
            megapixels=megapixels,
            bpp=bpp,
            time_s=elapsed_time,
            decode_time_s=decode_time_s,
            bit_exact=bit_exact,
            bit_exact_first_diff=bit_exact_first_diff,
            bit_exact_diff_count=bit_exact_diff_count,
            rgb_max_diff=rgb_max_diff,
            planes_exact=planes_exact,
            planes_diff_count=planes_diff_count,
        )
        return (metric, status)
    except Exception as e:
        detail = ""
        if isinstance(e, subprocess.TimeoutExpired):
            # Distinct from a crash: the binary is alive but wedged. Name the
            # lever, since the fix is either a genuinely slow operating point
            # (raise the ceiling) or a hung codec (a real defect to chase).
            detail += (
                f"\n  {Fore.YELLOW}Timed out after {e.timeout:.0f}s — the codec "
                f"did not finish a single iteration. Raise --codec-timeout if this "
                f"operating point is legitimately this slow, or set it to 0 to "
                f"disable the ceiling.{Style.RESET_ALL}"
            )
        if isinstance(e, subprocess.CalledProcessError):
            if e.stderr:
                detail += (
                    f"\n  {Fore.YELLOW}Standard Error Output:"
                    f"\n  {Fore.WHITE}{e.stderr.strip()}{Style.RESET_ALL}"
                )
            if e.stdout:
                detail += (
                    f"\n  {Fore.YELLOW}Standard Output (at time of failure):"
                    f"\n  {Fore.WHITE}{e.stdout.strip()}{Style.RESET_ALL}"
                )
        status = (
            f"{Fore.RED}✗ Error running {task.name()}: {e}{Style.RESET_ALL}{detail}"
        )
        metric = BenchmarkMetrics(
            name=task.name(),
            impl=task.impl.name,
            lang=task.impl.lang,
            build=task.impl.build,
            **_task_metric_fields(task),
            metric_basis=(
                "source" if task.impl.type == BenchmarkType.ENCODE else "golden"
            ),
            input_path=task.input_path,
            source_path=task.source_path,
            filesize=0,
            ssimulacra2=-1.0,
            iw_ssim=None,
            psnr=None,
            butteraugli=None,
            error=str(e),
            type=task.impl.type.value,
            format=task.impl.format.value,
            lossless=lossless,
            width=0,
            height=0,
            megapixels=0.0,
            bpp=0.0,
            # The run may have failed before/within the timed pass; the time is
            # meaningless for a failed row, so record 0.0 (also: elapsed_time may
            # be unbound if subprocess.run raised).
            time_s=0.0,
            decode_time_s=None,
            bit_exact=None,
            bit_exact_first_diff=None,
            bit_exact_diff_count=None,
            rgb_max_diff=None,
            planes_exact=None,
            planes_diff_count=None,
        )
        return (metric, status)
    finally:
        # Free this task's temp files the moment it's scored (size + IQA already
        # captured), so a huge sweep doesn't accumulate every encode+decode on
        # disk at once. Runs on both the success and error returns above. The
        # error path may not have written some files — tolerate that.
        if not keep_temp:
            for path in temp_files:
                try:
                    os.remove(path)
                except OSError:
                    pass


def _ensure_reference_decoders(benches: BenchList) -> None:
    """Build any missing reference decoders serially before the parallel pool.

    `_decode_to_ppm` lazily builds a missing decoder, but `build_rust_project`
    takes no cross-thread lock and would race on cargo's target dir if several
    workers triggered it at once. Resolve + build them up front instead. Normally
    a no-op (the suite builds everything before running) — this guards the
    `--skip-build` path."""
    seen: Set[str] = set()
    for task in benches:
        if task.impl.format is None:
            continue
        # Some variants can only be scored by a decoder of their own (XYB JPEG).
        for ref_name in (
            REFERENCE_DECODERS.get(task.impl.format),
            task.impl.scoring_decoder,
        ):
            if not ref_name or ref_name in seen:
                continue
            seen.add(ref_name)
            ref_dec = find_implementation_by_name(ref_name)
            if ref_dec and not os.path.exists(ref_dec.bin):
                build_project(ref_dec)


def generate_metrics(
    benches: BenchList,
    result_dir: str,
    max_workers: int,
    keep_temp: bool = False,
    pin_cpus: Optional[list[int]] = None,
    on_row: Optional[Callable[[BenchmarkTask, BenchmarkMetrics], None]] = None,
) -> list[BenchmarkMetrics]:
    """Generate file size and visual quality metrics, encoding tasks in parallel.

    Up to `max_workers` encode→decode→score pipelines run concurrently; each
    child is pinned to one thread, so a pool sized to the physical core count
    saturates the CPU without oversubscribing. Tasks are dispatched
    in binary-sorted order so an encoder's runs cluster in time, keeping its
    binary + shared libs hot in cache.

    `on_row` sees each result as soon as it exists, so a caller can save it.

    By default each task's temp files are deleted as soon as it's scored, so peak
    disk use stays bounded on large sweeps; `keep_temp` keeps every intermediate
    (and the staging dir) for inspection instead."""
    print(f"{Fore.BLUE}{'=' * 70}\nCOLLECTING METRICS\n{'=' * 70}\n")

    temp_dir = tempfile.mkdtemp()
    if keep_temp:
        print(f"Temporary outputs stored in: {temp_dir}")
    else:
        print(f"Staging temp outputs in: {temp_dir} (freed per task as scored)")
    print(f"Encoding with {max_workers} parallel worker(s), 1 thread each\n")

    # When pinning is on, hand each worker thread its own core (round-robin if
    # --jobs exceeds the pool) so every harness runs on a fixed, dedicated core.
    assign: "queue.Queue[int]" = queue.Queue()
    if pin_cpus:
        for i in range(max_workers):
            assign.put(pin_cpus[i % len(pin_cpus)])
        print(f"Pinning workers to cores {pin_cpus[:max_workers]} (core 0 reserved)\n")

    # Pin every child process to a single thread: covers rayon-/OMP-based codecs
    # and iqa-cli. The encode/decode also pass --threads 1 for codecs (e.g.
    # libavif) whose internal pool keys off the flag rather than these env vars.
    env = single_thread_env()

    # Shared golden-decode cache (PPMs and YCbCr planes): every decoder of a given
    # input scores against the same golden decode of it, so memoize that decode across
    # decoders instead of repeating it per decoder (see _golden_reference). Lives under
    # temp_dir, freed with it (or kept under --keep-temp).
    golden_cache = _new_golden_cache(temp_dir)

    # Build missing reference decoders up front (serial) to avoid a cargo race
    # inside the worker threads.
    _ensure_reference_decoders(benches)

    # Dispatch same-binary tasks together so their executable stays cache-hot;
    # ThreadPoolExecutor pulls from the queue in submission order.
    ordered = sorted(benches, key=lambda t: (t.impl.bin, t.label, t.input_path))

    metrics: list[BenchmarkMetrics] = []
    total = len(ordered)
    try:
        # Without pinning the queue is empty, and the workers stay unpinned.
        with ThreadPoolExecutor(max_workers, "", pin_worker, (assign,)) as executor:
            futures = {
                executor.submit(
                    _measure_one,
                    task,
                    temp_dir,
                    env,
                    golden_cache,
                    keep_temp,
                ): task
                for task in ordered
            }
            for done, future in enumerate(as_completed(futures), start=1):
                metric, status = future.result()
                print(f"[{done}/{total}] {status}")
                if metric is not None:
                    metrics.append(metric)
                    if on_row:
                        on_row(futures[future], metric)
    finally:
        # Default: drop the now-empty staging dir (plus any error-path stragglers
        # the per-task cleanup couldn't write). With --keep-temp, leave everything
        # in place and point the user at it.
        if keep_temp:
            print(f"\nTemporary outputs preserved at: {temp_dir}")
        else:
            shutil.rmtree(temp_dir, ignore_errors=True)

    return metrics
