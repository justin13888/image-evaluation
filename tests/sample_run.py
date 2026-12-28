"""A finished run with invented numbers, so the export and the site can be tested
without measuring anything: ``python tests/sample_run.py <directory>``."""

import json
import sys
from pathlib import Path

PHOTOS = [f"invented-{n}" for n in range(6)]
WIDTH, HEIGHT = 1200, 800
# Encoder: format, and its size relative to libjpeg-turbo.
LOSSY = {
    "libjpeg-turbo-encode": ("jpeg", 1.0),
    "mozjpeg-encode": ("jpeg", 0.9),
    "jpegli-encode": ("jpeg", 0.8),
    "libwebp-encode": ("webp", 0.75),
    "libavif-encode": ("avif", 0.6),
    "libjxl-encode": ("jxl", 0.55),
}
LOSSLESS = {
    "libpng-encode": ("png", 10.0),
    "libwebp-lossless-encode": ("webp", 8.0),
    "libjxl-lossless-encode": ("jxl", 7.0),
}
DECODERS = {"libjpeg-turbo-decode": "jpeg", "dav1d-decode": "avif"}


def _row(impl: str, operation: str, fmt: str, label: str, photo: str, **values) -> dict:
    return {
        "impl": impl,
        "type": operation,
        "format": fmt,
        "label": label,
        "source_path": f"invented/{photo}.ppm",
        "metric_basis": "source",
        "lossless": False,
        "error": None,
        "width": WIDTH,
        "height": HEIGHT,
        "megapixels": WIDTH * HEIGHT / 1e6,
        "filesize": 0,
        "bpp": 0.0,
        "ssimulacra2": 100.0,
        "iw_ssim": 1.0,
        "butteraugli": 0.0,
        "psnr": None,
        "bit_exact": None,
        **values,
    }


def _size(bpp: float) -> dict:
    return {"bpp": bpp, "filesize": round(bpp * WIDTH * HEIGHT / 8)}


def rows() -> list[dict]:
    lossy = [
        _row(
            impl,
            "encode",
            fmt,
            f"quality-{10 * step}",
            photo,
            **_size(scale * (1 + n / 10) * 0.1 * 1.6**step),
            ssimulacra2=20.0 + 9 * step,
            iw_ssim=0.90 + 0.012 * step,
            butteraugli=6.0 - 0.7 * step,
            psnr=28.0 + 2 * step,
        )
        for impl, (fmt, scale) in LOSSY.items()
        for n, photo in enumerate(PHOTOS)
        for step in range(9)
    ]
    lossless = [
        _row(
            impl, "encode", fmt, "lossless", photo,
            lossless=True, bit_exact=True, **_size(bpp),
        )
        for impl, (fmt, bpp) in LOSSLESS.items()
        for photo in PHOTOS
    ]  # fmt: skip
    decoders = [
        _row(
            impl, "decode", fmt, "quality-80", photo,
            metric_basis="golden", bit_exact=True, planes_exact=True, rgb_max_diff=0,
        )
        for impl, fmt in DECODERS.items()
        for photo in PHOTOS
    ]  # fmt: skip
    return lossy + lossless + decoders


def _timings() -> list[dict]:
    codecs = [(i, f, "encode") for i, (f, _) in LOSSY.items()]
    codecs += [(i, f, "decode") for i, f in DECODERS.items()]
    return [
        {
            "command": f"{impl} ({fmt}, {operation}, quality-80, t1, {photo}.ppm)",
            "mean": 0.01 * (n + 1),
            "stddev": 0.0001,
        }
        for n, (impl, fmt, operation) in enumerate(codecs)
        for photo in PHOTOS
    ]


def write(run: str | Path) -> Path:
    run = Path(run)
    manifest = {
        "timestamp": "2026-01-01T00:00:00+00:00",
        "cpu": "invented",
        "git": {"commit": "0" * 40, "dirty": False},
        "timing_conditions": {"virtual_machine": False},
        "libraries": {"invented": "1.0"},
        "benchmark_config": {
            "dataset": "invented",
            "dataset_description": "invented numbers, for testing the site",
            "dataset_homepage": "https://example.invalid/",
            "dataset_license": "none",
            "processing": [],
            "image_facets": {p: {"camera": "Invented", "file": p} for p in PHOTOS},
            "sample": None,
            "quality_steps": None,
            "quick": False,
        },
    }
    timings = _timings()
    files = {
        "quality/manifest.json": json.dumps(manifest),
        "quality/metrics.json": json.dumps(rows()),
        "performance/raw.json": json.dumps({"results": timings}),
        "performance/memory.csv": "name,peak_rss_kb\n"
        + "".join(f'"{t["command"]}",50000\n' for t in timings),
    }
    for name, text in files.items():
        path = run / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return run


if __name__ == "__main__":
    write(sys.argv[1])
