"""Names a run can ask for, and how each becomes files on disk."""

import functools
import hashlib
import json
import random
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from bench_lib import imageprep
from bench_lib.datasets import develop, fetch
from bench_lib.datasets.manifest import Image, Manifest, load_all

# A RAW dataset comes in two sizes: full resolution, and what a website serves.
WEB_LONG_EDGE = 2048
_DOWNLOADS = Path("data") / "raw"


@dataclass(frozen=True)
class Dataset:
    name: str
    manifest: Manifest
    long_edge: Optional[int] = None

    @property
    def description(self) -> str:
        size = f", resized to {self.long_edge} px" if self.long_edge else ""
        return self.manifest.description + size

    @property
    def processing(self) -> list[str]:
        """What was done to the original files before any codec saw them."""
        if self.manifest.kind == "raw":
            resize = f"Resized to {self.long_edge} pixels on the long edge, in linear light, with a Lanczos filter."
            return develop.srgb_steps(resize if self.long_edge else None)
        return [
            "Used as its publisher distributes it: finished pictures, not camera RAW. We do not know how each was developed, resized or compressed before.",
            "Turned upright, and converted to sRGB if tagged with another colour profile. 8 bits per channel.",
        ]

    def facets(self) -> dict[str, dict]:
        """What is known about each image, by the name it has in results."""
        fields = {"camera", "sensor", "cfa", "raw_bits", "iso", "scene", "recording"}
        return {
            image.id: {
                "file": Path(image.url or image.path or "").suffix[1:].upper(),
                **image.model_dump(include=fields, exclude_none=True),
            }
            for image in self.manifest.image
        }


@functools.cache
def datasets() -> dict[str, Dataset]:
    found: dict[str, Dataset] = {}
    for manifest in load_all().values():
        found[manifest.id] = Dataset(manifest.id, manifest)
        if manifest.kind == "raw":
            name = f"{manifest.id}-{WEB_LONG_EDGE}"
            found[name] = Dataset(name, manifest, WEB_LONG_EDGE)
    return found


def get(name: str) -> Dataset:
    try:
        return datasets()[name]
    except KeyError:
        known = ", ".join(sorted(datasets()))
        raise ValueError(f"unknown dataset {name!r}; there is {known}") from None


def _sha256(path: Path) -> str:
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def _fetch(manifest: Manifest, image: Image) -> Path:
    """The verified original of one image, downloaded on first use."""
    if image.path:
        path = Path(image.path)
        if not path.exists():
            raise FileNotFoundError(f"{manifest.id}/{image.id}: its file has moved")
    else:
        assert image.url and image.sha256  # the manifest guarantees both
        suffix = "".join(c for c in Path(image.url).suffix.lower() if c.isalnum())
        path = _DOWNLOADS / manifest.id / f"{image.id}.{suffix}"
        if not path.exists():
            print(f"  Downloading {image.id}...")
            path.parent.mkdir(parents=True, exist_ok=True)
            part = path.with_suffix(".part")
            request = urllib.request.Request(
                image.url, headers={"User-Agent": "image-codec-benchmark"}
            )
            with urllib.request.urlopen(request, timeout=120) as r:
                with open(part, "wb") as f:
                    while chunk := r.read(1 << 20):
                        f.write(chunk)
            if _sha256(part) != image.sha256:
                part.unlink()
                raise RuntimeError(f"{image.url}: the file changed (wrong SHA-256)")
            part.rename(path)
    if image.sha256 and _sha256(path) != image.sha256:
        raise RuntimeError(f"{path} does not match its manifest (wrong SHA-256)")
    return path


def developed_path(dataset: Dataset, image: Image, track: develop.Track) -> Path:
    import rawpy

    key = {
        "sha256": image.sha256,
        "libraw": list(rawpy.libraw_version),
        "develop": develop.DEVELOP_VERSION,
        "long_edge": dataset.long_edge,
        "track": track,
    }
    digest = hashlib.sha256(json.dumps(key, sort_keys=True).encode()).hexdigest()
    root = Path(imageprep.CACHE_ROOT) / "developed" / digest[:16]
    return root / f"{image.id}.ppm"


def _develop(manifest: Manifest, image: Image, track: develop.Track) -> None:
    """Write every size of one RAW that is missing; demosaicing dominates."""
    wanted = [
        (size, developed_path(size, image, track))
        for size in datasets().values()
        if size.manifest.id == manifest.id
    ]
    missing = [(size, path) for size, path in wanted if not path.exists()]
    if not missing:
        return
    linear = develop.load_raw(str(_fetch(manifest, image)))
    gain = develop.exposure_gain(linear)
    for size, path in missing:
        pixels = (
            develop.resize_linear(linear, size.long_edge) if size.long_edge else linear
        )
        develop.write_ppm(str(path), pixels, gain, track)


def _pick[T](items: list[T], name: str, sample: int | None) -> list[T]:
    """The same few items every time, so encoders and decoders get the same."""
    if sample is None or sample >= len(items):
        return items
    return random.Random(f"{name}_{sample}").sample(items, sample)


def files(
    name: str, track: develop.Track = "srgb", sample: int | None = None
) -> list[str]:
    """Source images of a dataset, downloaded and developed if needed.

    With ``sample``, only that many are prepared."""
    dataset = get(name)
    manifest = dataset.manifest
    if manifest.kind != "raw" and track != "srgb":
        raise ValueError(f"{name} has no {track} version: its images are 8-bit sRGB")
    if manifest.kind == "fetcher":
        return _pick(fetch.files(manifest.id), name, sample)
    images = _pick(manifest.image, name, sample)
    # Downloads wait on the network; developing needs about 1.5 GB per photo.
    with ThreadPoolExecutor(4) as pool:
        originals = list(pool.map(lambda i: _fetch(manifest, i), images))
    if manifest.kind == "images":
        return [str(path) for path in originals]
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(lambda i: _develop(manifest, i, track), images))
    return [str(developed_path(dataset, i, track)) for i in images]


def setup(name: str, force: bool = False) -> int:
    """Fetch, verify and prepare a dataset. Returns how many images it has."""
    if get(name).manifest.kind == "fetcher" and force:
        fetch.ensure_dataset(name, force=True)
    return len(files(name))
