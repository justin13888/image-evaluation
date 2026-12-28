"""One measurement: what is run, and what is recorded about it."""

import os
import secrets
import shlex
from typing import Dict, Optional, TypedDict

from pydantic import BaseModel

from bench_lib.catalog.model import (
    BenchmarkType,
    ImageFormats,
    Implementation,
    PPMImageFormat,
)


def generate_base32_string(length: int) -> str:
    # Base32 alphabet: A-Z and 2-7
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567"
    return "".join(secrets.choice(alphabet) for _ in range(length))


class BenchmarkTask(BaseModel):
    """
    A single benchmark task.
    """

    impl: Implementation
    # Concrete tunables passed to the binary as --param key=value.
    params: Dict[str, str]
    # Short, grammar-safe token for this operating point (no ',' or '='), e.g.
    # "perf" for the performance preset or "q80"/"d1.0" for a quality-sweep step.
    # Used in the hyperfine command name, identifiers, and plot keys.
    label: str
    input_path: str
    source_path: str
    iterations: int
    warmup: int
    threads: int
    discard_output: bool
    measure_memory: bool
    pin_cores: bool
    # CPU affinity for this task's harness, as a taskset cpu-list (e.g. "7" or
    # "1-7"). Set by the runner when pin_cores is on. None → no taskset wrapper. The quality pass
    # passes its per-worker core to cmd() directly rather than via this field.
    pin_cpu: Optional[str] = None
    # Decode-only: True when the encoded input was produced by the format's
    # dedicated lossless reference encoder (LOSSLESS_REFERENCE_ENCODERS),
    # so the added lossless decode path is distinguishable from the lossy one in the
    # metrics. Always False for encoder/null tasks and for mono-mode formats.
    input_lossless: bool = False

    def format_as_str(self) -> str:
        """
        Return string representation of implementation format (if any).
        """
        return self.impl.format.value if self.impl.format else "null"

    def name(self) -> str:
        # The operating-point label and thread mode are part of the name so a
        # single run can sweep both: they keep hyperfine command names unique and
        # let the summary parser recover each dimension. The basename is kept last
        # so a comma in a filename can never shift the earlier fields. The label
        # never contains ", " (enforced where labels are minted).
        return (
            f"{self.impl.name} ({self.format_as_str()}, {self.impl.type.value}, "
            f"{self.label}, t{self.threads}, {os.path.basename(self.input_path)})"
        )

    def identifier(self) -> str:
        """
        Unique identifier for this task.
        """
        return f"{self.impl.name}_{self.format_as_str()}_{self.label}_{os.path.basename(self.input_path)}_{generate_base32_string(8)}"

    def output_ext(self) -> Optional[ImageFormats]:
        """
        Output extension (e.g. .jpg, .jxl, .ppm) for this task.
        """
        if self.impl.type == BenchmarkType.DECODE:
            return PPMImageFormat.PPM
        else:
            return self.impl.format

    def cmd(
        self,
        output_path: str,
        iterations: Optional[int] = None,
        warmup: Optional[int] = None,
        discard: Optional[bool] = None,
        pin_cpu: Optional[str] = None,
    ) -> str:
        """
        Generate command based on output path.

        Optional `iterations` and `warmup` override the task's stored values,
        useful for one-shot metric collection runs. `discard` overrides the
        task's discard policy — metric collection passes `discard=False` so the
        binary actually writes an output file to measure/score. `pin_cpu`
        overrides the task's stored `pin_cpu` affinity (a taskset cpu-list): the
        quality pass passes its per-worker core here so each harness runs on its
        assigned core (the stored field carries the timing overlay's fixed core).
        """

        binary = self.impl.bin
        use_discard = self.discard_output if discard is None else discard

        # Build command
        cmd_parts = [
            binary,
            "--input",
            self.input_path,
            "--output",
            output_path,
            "--iterations",
            str(iterations if iterations is not None else self.iterations),
            "--warmup",
            str(warmup if warmup is not None else self.warmup),
            "--threads",
            str(self.threads),
        ]

        # Emit tunables as repeated --param key=value (sorted for deterministic
        # command strings). The binary reads only the keys it understands.
        for key in sorted(self.params):
            cmd_parts += ["--param", f"{key}={self.params[key]}"]

        if use_discard:
            cmd_parts.append("--discard")

        # Wrap with taskset to pin this harness to its assigned core(s) for
        # reproducible timing. The effective
        # affinity is the explicit `pin_cpu` override (quality pass: the worker's
        # core) else the task's stored `pin_cpu` (timing overlay: the fixed
        # dedicated core). The runner only
        # sets these when pin_cores is on and taskset is available.
        affinity = pin_cpu if pin_cpu is not None else self.pin_cpu
        if affinity is not None:
            cmd_parts = ["taskset", "-c", affinity] + cmd_parts

        command = shlex.join(cmd_parts)

        return command


# Build list is list[BenchmarkTask]
BenchList = list[BenchmarkTask]


class BenchmarkMetrics(TypedDict):
    name: str
    impl: str
    # Implementation language (e.g. "c", "c++", "rust", "c/asm") and build
    # ecosystem ("cpp"/"rust"). These differ for e.g. rav1d: a Rust library
    # benchmarked through the C++ harness (lang="rust", build="cpp").
    lang: str
    build: str
    # Operating-point label (e.g. "perf", "q80", "d1.0").
    label: str
    # Serialized tunables for this point (e.g. "effort=7;quality=80").
    params: str
    # The swept knob name and its value for this point (empty strings for
    # single-point/decode rows). Used to order/annotate rate-distortion curves
    # (lossy) or the effort axis of the lossless efficiency view.
    quality_axis: str
    quality_value: str
    input_path: str
    source_path: str
    # Encoded artifact size in bytes: the encoder's output, or — for a decoder —
    # the encoded input it consumed (the decoded PPM is raw/format-invariant). bpp
    # is derived from this, so it is input bitrate for decode rows. 0 on error.
    filesize: int
    # IQA scores from the iqa crate (via the iqa-cli binary). ssimulacra2:
    # 100 = identical, -1.0 on error. psnr in dB; None when non-finite
    # (pixel-identical -> +inf) or unavailable. ssim: 0..1, 1.0 = identical
    # (higher is better). butteraugli: >=0, 0.0 = identical (lower is better).
    # All but ssimulacra2 are None on error.
    ssimulacra2: float
    iw_ssim: Optional[float]
    psnr: Optional[float]
    butteraugli: Optional[float]
    # What the IQA scores above are measured against: "source" for encoders (vs the
    # original image) or "golden" for decoders (vs the format's reference decoder on
    # the same input, isolating decoder fidelity from the encoder loss both share).
    # A decoder with identical RGB therefore scores ∞/identical. A finite PSNR means
    # an approximate decode path, except in PLANE_JUDGED_DECODE_FORMATS, where a
    # decoder with exact YCbCr planes can still differ in RGB (see planes_exact).
    # "" for rows with no score.
    metric_basis: str
    error: Optional[str]
    type: str
    format: str
    # True for a lossless encoder's rows: pixel-identical round-trip,
    # so excluded from rate-distortion charts / BD-rate / Pareto and shown in the
    # lossless compression-efficiency view instead. For a *decode* row this instead
    # marks that the input came from the format's dedicated lossless reference encoder, separating the added lossless decode path from the lossy one;
    # encoder-side views ignore decode rows (they gate on type == "encode"), so the
    # reuse is unambiguous.
    lossless: bool
    # Image dimension metrics
    width: int
    height: int
    megapixels: float
    bpp: float  # bits per pixel = (filesize * 8) / (width * height)
    # Wall-clock seconds for the single pass (encode or decode) that produced this
    # row. One pass, no warmup/repeats, under the parallel worker pool,
    # so it includes contention from sibling tasks — a *relative* indicator of how
    # an operating point's cost scales, not the rigorous-timing overlay's isolated
    # measurement. 0.0 on error.
    time_s: float
    # Wall-clock seconds for the single reference-decode of THIS encoded output —
    # measured (never joined) by timing the decode the encoder path already does to
    # score IQA, so "quality vs decode time" is a real, drift-free axis. Same
    # single-pass/relative caveat as time_s. Only set on encode rows; None on decode
    # rows (their time_s already *is* a decode time) and on error.
    decode_time_s: Optional[float]
    # Definitive bit-exactness from a direct byte compare of the produced raster
    # against the reference it is scored against (decode rows: vs source for a
    # losslessly-encoded input, else vs the golden decoder; encode rows: vs source,
    # lossless encoders only). True/False where a ground-truth compare applies;
    # None where it does not (lossy encode rows) or the raster could not be read.
    # Independent of iqa-cli's PSNR (no rounding / non-finite inference).
    bit_exact: Optional[bool]
    # Diagnostics for a non-bit-exact row (both None when bit-exact or N/A): the
    # byte offset of the first differing sample, and the count of differing bytes.
    bit_exact_first_diff: Optional[int]
    bit_exact_diff_count: Optional[int]
    # Largest difference in any 8-bit RGB sample (0 when bit-exact). None where
    # bit_exact is, or when the two images differ in size.
    rgb_max_diff: Optional[int]
    # Whether the decoded YCbCr planes equal the golden decoder's, and how many
    # samples differ (None when the planes differ in size, depth or subsampling).
    # This, not bit_exact, says whether a decoder in PLANE_JUDGED_DECODE_FORMATS
    # is correct. Both None on every other row.
    planes_exact: Optional[bool]
    planes_diff_count: Optional[int]
