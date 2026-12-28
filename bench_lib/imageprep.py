"""Shared image canonicalization for every sweep.

Turning a source image into the 8-bit P6 PPM the codecs consume is the one
pre-processing step every sweep (quality, scaling, effort) must agree on — if
they diverged, a "lossless" round-trip could differ purely because the input was
prepared differently. This module is that single code path.
"""

import functools
import hashlib
import io
import json
import math
import os
import subprocess
import tempfile
from typing import Dict, Optional

from PIL import Image as PILImage
from PIL import ImageCms, ImageOps

from bench_lib.colour import SRGB_ICC, is_srgb

# Generated inputs live here, never beside the sources (one dataset is a git
# submodule). Every directory is named by a hash of what its file was made from,
# so a changed source, encoder or setting is a different path.
CACHE_ROOT = os.path.join("data", ".cache")

# Part of every PPM's key. Raise it when the conversion below changes.
CONVERSION_VERSION = 2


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


def _save_atomically(image: PILImage.Image, path: str, format: str) -> None:
    """Write through a temporary file, so no reader ever sees half an image."""
    folder = os.path.dirname(path) or "."
    os.makedirs(folder, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=folder, suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            image.save(f, format)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def to_canonical_ppm(src: str, out_ppm: str, target_px: Optional[int] = None) -> None:
    """Write ``src`` as the upright 8-bit sRGB PPM every codec is given, optionally
    scaled to about ``target_px`` pixels. Does nothing if ``out_ppm`` exists."""
    if os.path.exists(out_ppm):
        return
    with PILImage.open(src) as opened:
        icc = opened.info.get("icc_profile")
        image = ImageOps.exif_transpose(opened)
    if image.mode.startswith(("I", "F")):
        raise ValueError(f"{src}: only 8-bit images are supported")
    # PPM carries no profile, so pixels must already be sRGB when written.
    if icc and not is_srgb(icc):
        image = ImageCms.profileToProfile(
            image,
            ImageCms.ImageCmsProfile(io.BytesIO(icc)),
            ImageCms.ImageCmsProfile(io.BytesIO(SRGB_ICC)),
            renderingIntent=ImageCms.Intent.RELATIVE_COLORIMETRIC,
            outputMode="RGB",
            flags=ImageCms.Flags.BLACKPOINTCOMPENSATION,
        )
    image = image.convert("RGB")
    if target_px is not None:
        scale = math.sqrt(target_px / (image.width * image.height))
        size = (round(image.width * scale), round(image.height * scale))
        image = image.resize(size, PILImage.Resampling.LANCZOS)
    _save_atomically(image, out_ppm, "PPM")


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


def cached_ppm(src: str, target_px: Optional[int] = None, suffix: str = "") -> str:
    """Canonical PPM for ``src``, generated on first use. ``suffix`` is added to
    the file name so reports can tell sizes apart."""
    key = {
        "source": file_digest(src),
        "target_px": target_px,
        "conversion": CONVERSION_VERSION,
    }
    stem = os.path.splitext(os.path.basename(src))[0]
    out = os.path.join(_cache_dir("ppm", key), f"{stem}{suffix}.ppm")
    to_canonical_ppm(src, out, target_px)
    return out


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


def to_viewable_png(src: str, out_png: str) -> None:
    """Copy ``src`` to a PNG with the same pixels, for the report's gallery."""
    if not os.path.exists(out_png):
        with PILImage.open(src) as image:
            _save_atomically(image, out_png, "PNG")
