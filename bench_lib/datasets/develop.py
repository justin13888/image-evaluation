"""Turn camera RAW files into the pixels the codecs are given.

Every image goes through the same fixed steps, so no file is hand-tuned:

1. LibRaw demosaics (AHD for Bayer, its own method for X-Trans) with the camera's
   white balance, into linear 16-bit Rec. 2020. No LibRaw brightening or gamma.
2. One exposure gain brings the log-average luminance to 18% grey, limited to
   between 1x and 4x so night scenes stay dark.
3. Optional downscale in linear light.
4. A track encodes the result:
   - ``srgb``: highlights rolled off, clipped to sRGB, sRGB curve, 8-bit.
   - ``p3``: the same tone, Display P3 primaries, sRGB curve, 16-bit.
   - ``hdr``: no roll-off below the peak. Diffuse white is 203 nits (ITU-R
     BT.2408) and the peak 1000 nits. Rec. 2020 primaries, PQ curve, 16-bit.

This is not any camera's own look. It is meant to give codecs what a plain RAW
converter would: real demosaicing detail, real sensor noise, no JPEG history.
"""

import os
import tempfile
from collections.abc import Generator
from contextlib import contextmanager
from typing import Literal

import numpy as np

from bench_lib.colour import DISPLAY_P3, REC2020, SRGB, linear_rgb_matrix

Track = Literal["srgb", "p3", "hdr"]

# Part of the cache key and of every result. Raise it when any step changes.
DEVELOP_VERSION = 2

GREY = 0.18
GAIN_RANGE = (1.0, 4.0)
SHOULDER_START = 0.6
WHITE_NITS = 203.0
PEAK_NITS = 1000.0
_LUMA_2020 = np.array([0.2627, 0.6780, 0.0593], dtype=np.float32)
# Rows converted at a time: a 61 MP photo would otherwise need several GB.
_BAND = 256


def srgb_steps(resize: str | None = None) -> list[str]:
    """The ``srgb`` track in plain words, for readers of the results."""
    import rawpy

    libraw = ".".join(map(str, rawpy.libraw_version))
    steps = [
        f"Demosaiced by LibRaw {libraw} (AHD for Bayer sensors, its own method for X-Trans) with the camera's white balance, into linear 16-bit Rec. 2020. No sharpening or noise reduction.",
        "Brightened by one factor per photo, between 1x and 4x, so that its average reaches middle grey.",
        resize,
        "Highlights rolled off, then converted and clipped to sRGB, 8 bits per channel, without dithering.",
    ]
    return [step for step in steps if step]


def exposure_gain(linear: np.ndarray) -> float:
    luma = linear[::4, ::4] @ _LUMA_2020
    average = float(np.exp(np.mean(np.log(np.maximum(luma, 1e-4)))))
    return float(np.clip(GREY / average, *GAIN_RANGE))


def shoulder(x: np.ndarray, white: float) -> np.ndarray:
    """Identity up to ``SHOULDER_START``, then a smooth roll-off that reaches 1
    at ``white``. Slope is continuous at the join."""
    if white <= 1.0:
        return np.minimum(x, 1.0)
    room = 1.0 - SHOULDER_START
    t = np.clip((x - SHOULDER_START) / room, 0.0, None)
    end = (white - SHOULDER_START) / room
    # Extended Reinhard: slope 1 at t=0, value 1 at t=end.
    rolled = SHOULDER_START + room * t * (1.0 + t / end**2) / (1.0 + t)
    return np.where(x <= SHOULDER_START, x, np.minimum(rolled, 1.0))


def srgb_encode(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * x ** (1 / 2.4) - 0.055)


def pq_encode(nits: np.ndarray) -> np.ndarray:
    """SMPTE ST 2084."""
    m1, m2 = 2610 / 16384, 2523 / 4096 * 128
    c1, c2, c3 = 3424 / 4096, 2413 / 4096 * 32, 2392 / 4096 * 32
    y = np.clip(nits / 10000.0, 0.0, 1.0) ** m1
    return ((c1 + c2 * y) / (1.0 + c3 * y)) ** m2


def encode_track(linear: np.ndarray, gain: float, track: Track) -> np.ndarray:
    """Linear Rec. 2020 to integer samples. ``linear`` is 1.0 at sensor clip."""
    exposed = np.asarray(linear, dtype=np.float32) * np.float32(gain)
    if track == "hdr":
        nits = np.minimum(exposed * WHITE_NITS, PEAK_NITS)
        return np.rint(pq_encode(nits) * 65535.0).astype(np.uint16)
    primaries, levels = (SRGB, 255) if track == "srgb" else (DISPLAY_P3, 65535)
    matrix = linear_rgb_matrix(REC2020, primaries).astype(np.float32)
    encoded = srgb_encode(shoulder(exposed @ matrix.T, white=gain))
    return np.rint(encoded * levels).astype(np.uint8 if levels == 255 else np.uint16)


def resize_linear(linear: np.ndarray, long_edge: int) -> np.ndarray:
    from PIL import Image

    height, width = linear.shape[:2]
    scale = long_edge / max(height, width)
    if scale >= 1.0:
        return linear
    size = (round(width * scale), round(height * scale))
    planes = [
        Image.fromarray(np.ascontiguousarray(linear[..., c])).resize(
            size, Image.Resampling.LANCZOS
        )
        for c in range(3)
    ]
    # Lanczos can undershoot next to a bright edge; light cannot be negative.
    return np.maximum(np.stack([np.asarray(p) for p in planes], axis=-1), 0.0)


class UnsupportedRaw(ValueError):
    """LibRaw opens the file but does not know the camera well enough."""


def check_levels(black: list[int], white: int) -> None:
    """Refuse a file whose black level LibRaw misread.

    It opens files from cameras newer than itself without complaint, and the
    photo then comes out magenta. Real sensors have nearly equal black levels in
    all channels, so a spread gives the misreading away."""
    if max(black) - min(black) > 0.002 * white:
        raise UnsupportedRaw(
            f"black levels {black} differ between channels; this LibRaw version "
            "does not support the camera yet"
        )


def load_raw(path: str) -> np.ndarray:
    """Linear Rec. 2020 in 0..1, upright, 1.0 at sensor clip."""
    import rawpy
    from threadpoolctl import threadpool_limits

    with rawpy.imread(path) as raw:
        check_levels(list(raw.black_level_per_channel), int(raw.white_level))
        # LibRaw's threads race on X-Trans sensors (6x6 filters), so the pixels would
        # change from one run to the next.
        pattern = raw.raw_pattern
        threads = 1 if pattern is not None and pattern.shape == (6, 6) else None
        with threadpool_limits(threads):
            pixels = raw.postprocess(
                output_color=rawpy.ColorSpace.Rec2020,
                demosaic_algorithm=rawpy.DemosaicAlgorithm.AHD,
                highlight_mode=rawpy.HighlightMode.Clip,
                use_camera_wb=True,
                no_auto_bright=True,
                gamma=(1, 1),
                output_bps=16,
            )
    out = pixels.astype(np.float32)
    out /= 65535.0
    return out


@contextmanager
def _atomic(path: str) -> Generator[int]:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), suffix=".tmp")
    try:
        yield fd
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def write_ppm(path: str, linear: np.ndarray, gain: float, track: Track) -> None:
    """Encode and write a binary PPM; 16-bit samples are big-endian by definition."""
    height, width = linear.shape[:2]
    maximum = 255 if track == "srgb" else 65535
    with _atomic(path) as fd, os.fdopen(fd, "wb") as f:
        f.write(f"P6\n{width} {height}\n{maximum}\n".encode())
        for top in range(0, height, _BAND):
            band = encode_track(linear[top : top + _BAND], gain, track)
            f.write((band if maximum == 255 else band.astype(">u2")).tobytes())
