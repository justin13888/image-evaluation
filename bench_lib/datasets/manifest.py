"""Dataset manifests: one TOML file says what a dataset is and where it is from.

Shared ones live in ``datasets/`` and are committed. Ones made from your own
photos live in ``data/datasets/`` and stay on your machine."""

import tomllib
from pathlib import Path
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

SHARED = Path("datasets")
LOCAL = Path("data") / "datasets"


class Image(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Appears in results and file names, so it must not reveal anything private.
    id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]*$")
    sha256: Optional[str] = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    url: Optional[str] = None
    path: Optional[str] = None
    camera: Optional[str] = None
    sensor: Optional[Literal["full-frame", "aps-c", "mft", "medium"]] = None
    cfa: Optional[Literal["bayer", "x-trans"]] = None
    raw_bits: Optional[int] = None
    iso: Optional[int] = None
    # How the camera stored the file, in the words of its source.
    recording: Optional[str] = None
    scene: Optional[str] = None

    @model_validator(mode="after")
    def _has_a_verifiable_source(self):
        if self.url and not self.sha256:
            raise ValueError(f"{self.id}: a downloaded image needs a sha256")
        if not (self.url or self.path):
            raise ValueError(f"{self.id}: needs a url or a path")
        return self


class Manifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]*$")
    description: str
    content: Literal["photo", "screen", "synthetic"]
    # raw: camera files to develop. images: already-rendered pictures, listed
    # here. fetcher: images whose list comes from a function in fetch.py.
    kind: Literal["raw", "images", "fetcher"]
    license: str
    homepage: Optional[str] = None
    # Whether pictures (not just numbers) may appear on a published site.
    publish_images: bool = False
    image: list[Image] = []

    @model_validator(mode="after")
    def _images_are_unique(self):
        ids = [image.id for image in self.image]
        if len(ids) != len(set(ids)):
            raise ValueError(f"{self.id}: image ids repeat")
        if (self.kind == "fetcher") == bool(self.image):
            raise ValueError(f"{self.id}: only kind=fetcher has no image list")
        return self


def load(path: Path) -> Manifest:
    with open(path, "rb") as f:
        manifest = Manifest.model_validate(tomllib.load(f))
    if manifest.id != path.stem:
        raise ValueError(f"{path}: id is {manifest.id!r}, expected {path.stem!r}")
    return manifest


def load_all() -> dict[str, Manifest]:
    found: dict[str, Manifest] = {}
    for path in [*sorted(SHARED.glob("*.toml")), *sorted(LOCAL.glob("*.toml"))]:
        manifest = load(path)
        if manifest.id in found:
            raise ValueError(f"two datasets are called {manifest.id!r}")
        found[manifest.id] = manifest
    return found
