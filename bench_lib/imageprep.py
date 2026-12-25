"""Shared image canonicalization for every sweep.

Turning a source image into the 8-bit P6 PPM the codecs consume is the one
pre-processing step every sweep (quality, scaling, effort) must agree on — if
they diverged, a "lossless" round-trip could differ purely because the input was
prepared differently. This module is that single code path: one ImageMagick
conversion, one optional downscale, one atomic publish. Keep it dependency-light (PIL + ImageMagick) so it has no import cycle
with ``runner``/``scaling``/``effort``, which all call it.
"""

import functools
import hashlib
import json
import math
import os
import subprocess
import tempfile
from typing import Dict, Optional

from PIL import Image as PILImage

from bench_lib.colour import SRGB_ICC, is_srgb

# Generated inputs live here, never beside the sources (one dataset is a git
# submodule). Every directory is named by a hash of what its file was made from,
# so a changed source, encoder or setting is a different path.
CACHE_ROOT = os.path.join("data", ".cache")

# Part of every PPM's key. Raise it when the conversion below changes.
CONVERSION_VERSION = 1


# Wall-clock ceiling for a single codec / conversion subprocess, in seconds.
# The metric pass runs every binary with ``--iterations 1``, so this is generous
# by orders of magnitude against any observed operating point; it exists so a
# wedged encoder or decoder fails its row instead of stalling a worker thread
# forever. ``--codec-timeout`` overrides it via :func:`set_codec_timeout`.
DEFAULT_CODEC_TIMEOUT_S: float = 1800.0

_codec_timeout_s: float = DEFAULT_CODEC_TIMEOUT_S


def set_codec_timeout(seconds: Optional[float]) -> None:
    """Set the per-subprocess timeout every sweep shares. ``None`` restores the
    default; a non-positive value disables the timeout entirely (the pre-existing
    behaviour, for anyone deliberately profiling a very slow point)."""
    global _codec_timeout_s
    if seconds is None:
        _codec_timeout_s = DEFAULT_CODEC_TIMEOUT_S
    else:
        _codec_timeout_s = float(seconds)


def codec_timeout() -> Optional[float]:
    """Timeout to pass to ``subprocess.run``; ``None`` means no limit."""
    return _codec_timeout_s if _codec_timeout_s > 0 else None


def single_thread_env() -> Dict[str, str]:
    """Process environment that pins rayon-/OMP-based codecs (and iqa-cli) to a
    single thread, so a parallel pool of one-thread tasks saturates the CPU
    without oversubscribing it."""
    return {**os.environ, "RAYON_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"}


def image_pixels(path: str) -> int:
    """Pixel count (w*h) of an image, via PIL. 0 if unreadable."""
    try:
        with PILImage.open(path) as im:
            w, h = im.size
            return int(w) * int(h)
    except Exception:
        return 0


def to_canonical_ppm(src: str, out_ppm: str, target_px: Optional[int] = None) -> bool:
    """Canonicalize ``src`` into an 8-bit P6 PPM at ``out_ppm`` (forced 8-bit,
    since not every implementation handles 16-bit PPM), optionally downscaling to
    ~``target_px`` pixels (aspect-preserving) when ``target_px`` is given.

    The conversion goes to a unique temp file that is atomically ``os.replace``d
    onto ``out_ppm``, so a concurrent reader (the parallel pre-generation pool)
    never observes a half-written PPM. The temp name carries no ``.ppm``
    extension, so the output format is forced with ImageMagick's ``ppm:`` prefix
    rather than inferred from the suffix.

    Returns True on success (including when ``out_ppm`` already exists); False
    only when a requested downscale cannot measure the source's pixel count.
    """
    if os.path.exists(out_ppm):
        return True
    with PILImage.open(src) as image:
        icc = image.info.get("icc_profile")
    # PPM carries no profile, so pixels must already be sRGB when written.
    colour: list[str] = []
    profile: Optional[str] = None
    if icc and not is_srgb(icc):
        profile_fd, profile = tempfile.mkstemp(suffix=".icc")
        with os.fdopen(profile_fd, "wb") as f:
            f.write(SRGB_ICC)
        colour = ["-intent", "Relative", "-black-point-compensation"]
        colour += ["-profile", profile]
    resize: list[str] = []
    if target_px is not None:
        src_px = image_pixels(src)
        if src_px <= 0:
            return False
        # Percentage resize keeps the aspect ratio; the *actual* pixel count is
        # read back from the result by callers, not assumed from target_px.
        pct = 100.0 * math.sqrt(target_px / src_px)
        resize = ["-resize", f"{pct}%"]
    os.makedirs(os.path.dirname(out_ppm) or ".", exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(out_ppm) or ".", suffix=".tmp")
    os.close(fd)
    try:
        subprocess.run(
            [
                "convert",
                src,
                "-auto-orient",
                *colour,
                *resize,
                "-depth",
                "8",
                f"ppm:{tmp}",
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=codec_timeout(),
        )
        os.replace(tmp, out_ppm)
    finally:
        for path in (tmp, profile):
            if path and os.path.exists(path):
                os.remove(path)
    return True


@functools.lru_cache(maxsize=None)
def _file_digest(path: str, size: int, mtime_ns: int) -> str:
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def file_digest(path: str) -> str:
    """SHA-256 of a file, computed once per version of it per process."""
    stat = os.stat(path)
    return _file_digest(os.path.abspath(path), stat.st_size, stat.st_mtime_ns)


def _cache_dir(kind: str, key: Dict[str, object]) -> str:
    digest = hashlib.sha256(json.dumps(key, sort_keys=True).encode()).hexdigest()
    return os.path.join(CACHE_ROOT, kind, digest[:16])


def cached_ppm(
    src: str, target_px: Optional[int] = None, suffix: str = ""
) -> Optional[str]:
    """Canonical PPM for ``src``, generated on first use. ``suffix`` is added to
    the file name so reports can tell sizes apart. None if it cannot be made."""
    key = {
        "source": file_digest(src),
        "target_px": target_px,
        "conversion": CONVERSION_VERSION,
    }
    stem = os.path.splitext(os.path.basename(src))[0]
    out = os.path.join(_cache_dir("ppm", key), f"{stem}{suffix}.ppm")
    return out if to_canonical_ppm(src, out, target_px) else None


def cached_encode(binary: str, ppm: str, params: Dict[str, str], name: str) -> str:
    """Encode ``ppm`` with a reference encoder, for use as a decoder input.

    Codecs are linked statically, so hashing the binary covers their version.
    Single-threaded: this is never timed, and decoders are scored against the
    reference decode of the same file, so threads cannot change a result."""
    key = {
        "encoder": file_digest(binary),
        "input": file_digest(ppm),
        "params": params,
    }
    target = os.path.join(_cache_dir("encoded", key), name)
    if os.path.exists(target):
        return target
    print(f"Generating {target}...")
    os.makedirs(os.path.dirname(target), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(target), suffix=".tmp")
    os.close(fd)
    cmd = [binary, "--input", ppm, "--output", tmp]
    cmd += ["--iterations", "1", "--warmup", "0", "--threads", "1"]
    for k, v in sorted(params.items()):
        cmd += ["--param", f"{k}={v}"]
    try:
        subprocess.run(
            cmd,
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            env=single_thread_env(),
            timeout=codec_timeout(),
        )
        os.replace(tmp, target)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    return target


def to_viewable_png(src: str, out_png: str) -> bool:
    """Publish ``src`` (typically the canonical PPM the codecs consumed) as a
    lossless PNG at ``out_png`` for browser display — once, atomically.

    The report gallery needs a browser-renderable original to toggle against
    each reconstruction; the PPM is not one. Many scoring tasks share the same
    source, so this is a no-op when ``out_png`` already exists and writes via a
    temp file + ``os.replace`` (forcing the format with ImageMagick's ``png:``
    prefix), so a concurrent reader never sees a half-written file. The pixels
    are unchanged (PPM->PNG is lossless). Returns True on success (including
    already-present)."""
    if os.path.exists(out_png):
        return True
    os.makedirs(os.path.dirname(out_png) or ".", exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(out_png) or ".", suffix=".tmp")
    os.close(fd)
    try:
        subprocess.run(
            ["convert", src, f"png:{tmp}"],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=codec_timeout(),
        )
        os.replace(tmp, out_png)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    return True
