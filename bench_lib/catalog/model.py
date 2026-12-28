"""What a codec is, and what a setting of one looks like."""

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ImageFormat(StrEnum):
    JPEG = "jpeg"
    PNG = "png"
    WEBP = "webp"
    AVIF = "avif"
    JXL = "jxl"


class Operation(StrEnum):
    ENCODE = "encode"
    DECODE = "decode"


# File names end in these.
EXTENSIONS = {
    ImageFormat.JPEG: "jpg",
    ImageFormat.PNG: "png",
    ImageFormat.WEBP: "webp",
    ImageFormat.AVIF: "avif",
    ImageFormat.JXL: "jxl",
}

# A value of a setting. Files and command lines spell it the same way.
Value = bool | int | float | str


def text(value: Value) -> str:
    """How a value is written on a command line and in a label."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


class Strict(BaseModel):
    """Unknown names and wrong types are errors, and nothing changes afterwards."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


class Settings(Strict):
    """Base of the generated classes in ``settings.py``, one per codec.

    A setting that is not given is left to the library."""

    codec: str

    def given(self) -> dict[str, Value]:
        return self.model_dump(exclude={"codec"}, exclude_none=True)

    def params(self) -> dict[str, str]:
        """What the codec's program is given with ``--param``."""
        return {name: text(value) for name, value in self.given().items()}


class Setting(Strict):
    """What a program says about one of its settings with ``--describe``."""

    name: str
    kind: Literal["int", "float", "bool", "choice"]
    min: float | None
    max: float | None
    choices: tuple[str, ...]
    # The library's names for it, as in upstream.lock.
    upstream: tuple[str, ...]


class TunedOn(Strict):
    """What the authors optimized an encoder for."""

    metric: str
    source: str
    # Only with these settings.
    when: dict[str, Value] = {}


class Recommended(Strict):
    """Settings an encoder's authors recommend for photos."""

    encoder: str
    settings: dict[str, Value]
    says: str
    source: str
    lossless: bool = False


class Library(Strict):
    name: str
    # A release on crates.io, or a commit.
    version: str
    # The latest release it contains. Empty if there never was one.
    release: str
    license: str

    @property
    def shown(self) -> str:
        if self.version == self.release:
            return f"{self.name} {self.version}"
        return f"{self.name} {self.release} at {self.version[:10]}".replace("  ", " ")


class Codec(Strict):
    """One program: an encoder or a decoder."""

    name: str
    operation: Operation
    # None for the null codecs, which take any file.
    format: ImageFormat | None
    # The folder in implementations/<build>/.
    project: str
    build: Literal["cpp", "rust"]
    # What the library is written in. A Rust library can sit behind a C interface.
    language: str
    program: str
    settings: tuple[Setting, ...]
    # Unusual files a decoder says it can read, such as "lossless-jpeg".
    accepts: tuple[str, ...] = ()


class Project(Strict):
    """One codec folder. Everything in ``codec.toml`` and what is generated next to it."""

    name: str
    build: Literal["cpp", "rust"]
    folder: str
    format: ImageFormat | None = None
    language: str
    about: str
    threads: str
    libraries: tuple[Library, ...]
    excluded: dict[str, str] = Field(
        default={}, description="Settings left out, and why"
    )
    accepts: tuple[str, ...] = ()
    recommended: tuple[Recommended, ...] = ()
    tuned_on: tuple[TunedOn, ...] = ()
    codecs: tuple[Codec, ...]
