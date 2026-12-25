"""Make a dataset from a folder of your own photos."""

import hashlib
import os
import re
from pathlib import Path

from bench_lib.datasets import develop
from bench_lib.datasets.manifest import LOCAL, SHARED, Image, Manifest

RAW = {".3fr", ".arw", ".cr2", ".cr3", ".dng", ".nef", ".orf", ".ori", ".pef"}
RAW |= {".raf", ".raw", ".rw2", ".srw"}
RENDERED = {".png", ".tif", ".tiff", ".jpg", ".jpeg", ".webp", ".ppm"}


def _raw_facts(path: Path) -> dict:
    """Only what describes the picture technically. GPS, dates, serial numbers
    and owner names are never read."""
    import rawpy

    with rawpy.imread(str(path)) as raw:
        develop.check_levels(list(raw.black_level_per_channel), int(raw.white_level))
        pattern = raw.raw_pattern
        cfa = "x-trans" if pattern is not None and pattern.shape[0] == 6 else "bayer"
        return {
            "cfa": cfa,
            "iso": int(raw.other.iso_speed) or None,
            "raw_bits": int(raw.white_level).bit_length(),
        }


def _toml(manifest: Manifest) -> str:
    def value(v) -> str:
        if isinstance(v, bool):
            return str(v).lower()
        if isinstance(v, int):
            return str(v)
        return '"' + v.replace("\\", "\\\\").replace('"', '\\"') + '"'

    top = manifest.model_dump(exclude={"image"}, exclude_none=True)
    lines = [f"{k} = {value(v)}" for k, v in top.items()]
    for image in manifest.image:
        lines += ["", "[[image]]"]
        fields = image.model_dump(exclude_none=True)
        lines += [f"{k} = {value(v)}" for k, v in fields.items()]
    return "\n".join(lines) + "\n"


def add_dataset(
    folder: Path, name: str, publish_images: bool, license: str
) -> tuple[Path, list[str]]:
    """Write a local manifest. Returns its path and the files it had to skip."""
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name):
        raise ValueError("a dataset name is lowercase letters, digits and dashes")
    target = LOCAL / f"{name}.toml"
    if target.exists() or (SHARED / f"{name}.toml").exists():
        raise ValueError(f"there already is a dataset called {name!r}")
    paths = sorted(p for p in folder.expanduser().rglob("*") if p.is_file())
    raws = [p for p in paths if p.suffix.lower() in RAW]
    chosen = raws or [p for p in paths if p.suffix.lower() in RENDERED]
    images: dict[str, Image] = {}
    skipped: list[str] = []
    for path in chosen:
        with open(path, "rb") as f:
            digest = hashlib.file_digest(f, "sha256").hexdigest()
        # File names can say who or where, so results carry a hash instead.
        image_id = f"img-{digest[:12]}"
        try:
            facts = _raw_facts(path) if raws else {}
        except Exception as e:
            skipped.append(f"{path.name}: {e}")
            continue
        source = path.resolve()
        if not raws:
            # Later steps name things after the file, so give them a neutral one.
            source = (LOCAL / name / f"{image_id}{path.suffix.lower()}").absolute()
            source.parent.mkdir(parents=True, exist_ok=True)
            if not source.exists():
                os.symlink(path.resolve(), source)
        images[image_id] = Image(id=image_id, sha256=digest, path=str(source), **facts)
    if not images:
        raise ValueError(f"no usable photos in {folder}")
    manifest = Manifest(
        id=name,
        description=f"{len(images)} local {'RAW photos' if raws else 'images'}",
        content="photo",
        kind="raw" if raws else "images",
        license=license,
        publish_images=publish_images,
        image=list(images.values()),
    )
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(_toml(manifest))
    return target, skipped
