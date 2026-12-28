"""One measurement: what is run, and what is recorded about it."""

import shlex
from dataclasses import dataclass, field
from pathlib import Path
from collections.abc import Mapping
from typing import Any, TypedDict, cast

from bench_lib.catalog.model import Codec


def typed[T](kind: type[T], values: Mapping[str, Any]) -> T:
    """``values`` as a TypedDict, for when a type checker cannot see its keys."""
    if values.keys() != kind.__annotations__.keys():
        wrong = sorted(values.keys() ^ kind.__annotations__.keys())
        raise KeyError(f"{kind.__name__}: missing or unknown {', '.join(wrong)}")
    return cast(T, dict(values))


@dataclass(frozen=True)
class Task:
    """One codec, with fixed settings, on one file."""

    codec: Codec
    # The series of the study, or the name of the decoder.
    series: str
    role: str
    # The point of the series, such as "quality-80". For a decoder, that of its input.
    label: str
    input_path: str
    # The photo the input was made from.
    source_path: str
    params: dict[str, str] = field(default_factory=dict)
    # The encoder's files should give back the exact photo. For a decoder: its input
    # was made that way.
    lossless: bool = False
    # Timed carefully too.
    timed: bool = False
    scored_by: str | None = None
    # Tasks of one unit run one after another, in the same process of a split run.
    unit: str = ""
    # Names of tasks that ask less of the encoder. Where one takes too long, this is
    # not tried.
    easier: tuple[str, ...] = ()
    # How often the codec runs in one process.
    passes: int = 1
    warmup: int = 0
    core: int | None = None

    @property
    def name(self) -> str:
        kind = self.codec.format or "null"
        return (
            f"{self.series} ({kind}, {self.codec.operation}, {self.label}, "
            f"{Path(self.input_path).name})"
        )

    def command(self, output: str, *extra: str, discard: bool = False) -> list[str]:
        words = ["taskset", "-c", str(self.core)] if self.core is not None else []
        words += [self.codec.program, "--input", self.input_path, "--output", output]
        words += ["--iterations", str(self.passes), "--warmup", str(self.warmup)]
        words += ["--threads", "1"]
        for name, value in sorted(self.params.items()):
            words += ["--param", f"{name}={value}"]
        return [*words, *extra, *(["--discard"] if discard else [])]

    def shell(self) -> str:
        """The command that is timed: nothing is written."""
        return shlex.join(self.command("/dev/null", discard=True))


class Row(TypedDict):
    """The result of one task. What could not be measured is None, never a number."""

    # Position in the study, so tables do not depend on who finished first.
    index: int
    task_id: str
    series: str
    role: str
    codec: str
    format: str
    type: str
    label: str
    settings: dict[str, str]
    lossless: bool
    timed: bool
    input_path: str
    source_path: str
    # None, or why there is no result.
    error: str | None
    # There is none because it took too long, or an easier setting did.
    slow: bool
    width: int | None
    height: int | None
    megapixels: float | None
    # Size of the encoded file, also for a decoder.
    filesize: int | None
    bpp: float | None
    # One run among others on a busy machine. Good for choosing how often to repeat
    # it when timing, not for comparing codecs.
    time_s: float | None
    # "source" if judged against the photo, "golden" if against the reference decoder.
    metric_basis: str | None
    ssimulacra2: float | None
    iw_ssim: float | None
    butteraugli: float | None
    # None also if every pixel is the same.
    psnr: float | None
    # Of the RGB pixels. None for lossy encoders.
    bit_exact: bool | None
    bit_exact_diff_count: int | None
    rgb_max_diff: int | None
    # Of the YCbCr planes, for formats that are judged on them.
    planes_exact: bool | None
    planes_diff_count: int | None
