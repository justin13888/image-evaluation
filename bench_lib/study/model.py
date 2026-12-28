"""A study: exactly what is measured, on which photos, and for how long.

It is written in Python, where the settings of every codec are checked, and saved as
``study.json`` in the run directory. That file is all a run needs."""

import re
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, model_validator

from bench_lib.catalog.model import (
    Codec,
    ImageFormat,
    Operation,
    Strict,
    Value,
    text,
)
from bench_lib.catalog.registry import CODECS
from bench_lib.catalog.settings import AnySettings

# Raised when a saved study can no longer be read by newer code.
CONTRACT = 1

# Names end up in file names and in the names of timings, which are parsed back.
_NAME = re.compile(r"[a-z0-9][a-z0-9_.@+-]*")

# usual: the setting most people get. variant: another way to encode.
# speed: only faster or slower. recommended: what the authors advise for photos.
Role = Literal["usual", "variant", "speed", "recommended"]


class Point(Strict):
    """One setting that is measured."""

    label: str
    settings: AnySettings


class Series(Strict):
    """One encoder with fixed settings, measured at several values of one of them."""

    name: str
    # With the usual value of ``axis``, which is the one that is timed.
    settings: AnySettings
    axis: str | None = None
    # From the easiest to encode to the hardest: if one takes too long, the ones
    # after it are not tried.
    values: tuple[Value, ...] = Field(default=(), strict=False)
    lossless: bool = False
    role: Role = "usual"
    about: str = ""
    # Who recommends it, for that role.
    source: str = ""
    # The next easier series of the same encoder. Where it takes too long on a
    # photo, this one is not tried.
    harder_than: str | None = None
    # For files that the usual decoder of the format shows wrongly.
    scored_by: str | None = None

    @property
    def codec(self) -> Codec:
        return CODECS[self.settings.codec]

    @property
    def format(self) -> ImageFormat:
        assert self.codec.format  # checked below
        return self.codec.format

    def at(self, value: Value) -> Point:
        assert self.axis
        given = {**self.settings.model_dump(exclude_none=True), self.axis: value}
        return Point(
            label=f"{self.axis}-{text(value)}",
            settings=type(self.settings).model_validate(given),
        )

    @property
    def usual(self) -> Point:
        if self.axis is None:
            return Point(label="fixed", settings=self.settings)
        return self.at(self.settings.given()[self.axis])

    @property
    def points(self) -> list[Point]:
        return [self.at(value) for value in self.values] or [self.usual]

    def some(self, count: int) -> "Series":
        """With ``count`` values spread over all of them, and always the usual one."""
        last = len(self.values) - 1
        if count > last:
            return self
        kept = {round(i * last / max(count - 1, 1)) for i in range(count)}
        usual = self.settings.given().get(self.axis or "")
        values = tuple(v for i, v in enumerate(self.values) if i in kept or v == usual)
        return self.model_copy(update={"values": values})

    @model_validator(mode="after")
    def _check(self) -> Self:
        if not _NAME.fullmatch(self.name):
            raise ValueError(f"{self.name!r} is not a usable name")
        codec = CODECS[self.settings.codec]
        if codec.operation != Operation.ENCODE or codec.format is None:
            raise ValueError(f"{self.name}: {codec.name} is not an encoder")
        if (self.axis is None) != (not self.values):
            raise ValueError(f"{self.name}: `axis` and `values` belong together")
        if self.axis and self.settings.given().get(self.axis) not in self.values:
            raise ValueError(
                f"{self.name}: settings need one of `values` for {self.axis}"
            )
        if self.scored_by and self.scored_by not in CODECS:
            raise ValueError(f"{self.name}: there is no {self.scored_by}")
        if (self.role == "recommended") != bool(self.source):
            raise ValueError(f"{self.name}: a recommendation needs a source")
        labels = [point.label for point in self.points]  # also checks every value
        if len(set(labels)) < len(labels):
            raise ValueError(f"{self.name}: some values are the same")
        return self


class Inputs(Strict):
    """Files for the decoders, made by an encoder."""

    made_by: Series
    # What a decoder must say it ``accepts`` to be given these, if they are unusual.
    needs: str | None = None


class Timing(Strict):
    """Careful timing, one codec at a time on a quiet machine."""

    # usual: every series at its usual setting, and the ends of lossless ones.
    which: Literal["usual", "all"] = "usual"
    # Spread over the sizes. None: all.
    photos: int | None = 5
    # Most passes in one process. Slow codecs get fewer.
    passes: int = Field(default=10, ge=1)
    memory: bool = True


class Scaling(Strict):
    """How time grows with the size of a photo."""

    photos: int = 3
    megapixels: tuple[float, ...] = Field(default=(0.25, 0.5, 1.0, 2.0), strict=False)


class Effort(Strict):
    """Every speed of an encoder, at one quality."""

    series: tuple[Series, ...] = Field(strict=False)
    photos: int = 4
    megapixels: float = 1.0


class Study(Strict):
    contract: Literal[1] = CONTRACT
    name: str
    about: str = ""
    dataset: str
    # How many photos, picked at random but always the same ones. None: all.
    photos: int | None = None
    encoders: tuple[Series, ...] = Field(default=(), strict=False)
    decoders: tuple[str, ...] = Field(default=(), strict=False)
    inputs: tuple[Inputs, ...] = Field(default=(), strict=False)
    # For one encode or decode, on one thread.
    limit_s: float = Field(default=10.0, gt=0)
    timing: Timing | None = Timing()
    scaling: Scaling | None = None
    effort: Effort | None = None

    @property
    def formats(self) -> list[ImageFormat]:
        used = {s.format for s in self.encoders}
        used |= {f for d in self.decoders if (f := CODECS[d].format)}
        return [f for f in ImageFormat if f in used]

    def series(self, name: str) -> Series:
        return next(s for s in self.encoders if s.name == name)

    def only(self, formats: list[ImageFormat]) -> "Study":
        """Without the other formats."""
        effort = self.effort
        if effort:
            kept = tuple(s for s in effort.series if s.format in formats)
            effort = effort.model_copy(update={"series": kept})
        return self.model_copy(
            update={
                "encoders": tuple(s for s in self.encoders if s.format in formats),
                "decoders": tuple(
                    d for d in self.decoders if CODECS[d].format in formats
                ),
                "inputs": tuple(i for i in self.inputs if i.made_by.format in formats),
                "effort": effort,
            }
        )

    def quick(self) -> "Study":
        """Few points: the usual setting of lossless series, 5 or 6 of lossy ones, one
        input per decoder, and no series that differ only in speed."""
        kept = [s for s in self.encoders if s.role != "speed"]
        return self.model_copy(
            update={
                "encoders": tuple(_alone(s).some(0 if s.lossless else 5) for s in kept),
                "inputs": tuple(
                    i.model_copy(update={"made_by": i.made_by.some(0)})
                    for i in self.inputs
                ),
            }
        )

    def save(self, path: Path) -> None:
        path.write_text(self.model_dump_json(indent=1, exclude_defaults=False) + "\n")

    @classmethod
    def load(cls, path: Path) -> "Study":
        return cls.model_validate_json(path.read_text())

    @model_validator(mode="after")
    def _check(self) -> Self:
        names = [s.name for s in self.encoders]
        if len(set(names)) < len(names):
            twice = {n for n in names if names.count(n) > 1}
            raise ValueError(f"series with the same name: {', '.join(sorted(twice))}")
        for series in self.encoders:
            easier = series.harder_than
            if easier and names.index(series.name) < _index(names, easier, series.name):
                raise ValueError(f"list {easier} before the harder {series.name}")
        for name in self.decoders:
            if name not in CODECS or CODECS[name].operation != Operation.DECODE:
                raise ValueError(f"{name} is not a decoder")
        covered = {i.made_by.format for i in self.inputs}
        for name in self.decoders:
            if CODECS[name].format not in covered:
                raise ValueError(f"there are no inputs for {name}")
        return self


def _alone(series: Series) -> Series:
    return series.model_copy(update={"harder_than": None})


def _index(names: list[str], easier: str, harder: str) -> int:
    if easier not in names:
        raise ValueError(f"{harder} is harder than {easier}, which is not in the study")
    return names.index(easier)
