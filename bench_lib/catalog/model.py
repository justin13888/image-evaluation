"""What a codec is and which settings it has."""

from enum import Enum
from typing import Dict, Literal, Optional, Tuple, Union

from pydantic import BaseModel


class ImageFormat(str, Enum):
    JPEG = "jpeg"
    PNG = "png"
    WEBP = "webp"
    AVIF = "avif"
    JXL = "jxl"


class PPMImageFormat(str, Enum):
    PPM = "ppm"


ImageFormats = Union[ImageFormat, PPMImageFormat]


FORMAT_EXT_MAP: Dict[ImageFormats, str] = {
    ImageFormat.JPEG: "jpg",
    ImageFormat.PNG: "png",
    ImageFormat.WEBP: "webp",
    ImageFormat.AVIF: "avif",
    ImageFormat.JXL: "jxl",
    PPMImageFormat.PPM: "ppm",
}


class BenchmarkMode(str, Enum):
    ENCODE = "encode"
    DECODE = "decode"
    BOTH = "both"


class BenchmarkType(str, Enum):
    ENCODE = "encode"
    DECODE = "decode"


class Implementation(BaseModel):
    name: str
    build: Literal["cpp", "rust"]
    lang: str
    # Binary path
    bin: str
    type: BenchmarkType
    # Image format supported. None implies any format (e.g., null implementation)
    format: Optional[ImageFormat]
    # Provenance for derived secondary-knob series (see `Variant` / `_expand_variants`):
    # None  -> a hand-written base implementation;
    # "curated" -> a default-on variant (--params variants);
    # "oat"  -> a one-at-a-time variant only run under --params all.
    # Variants reuse their base's `bin`, so they add no build target.
    variant_kind: Optional[Literal["curated", "oat"]] = None
    # A decoder that exists only to score another encoder's output (not a
    # first-class codec under test), so it is excluded from the decoder sweep but
    # still built and reachable via `scoring_decoder`. E.g. jpegli-decode, wired
    # solely to recover sRGB from XYB JPEGs.
    scoring_only: bool = False
    # Override the format's reference decoder for metric scoring. Set by variants
    # whose output an ordinary decoder cannot recover (e.g. XYB JPEGs, which the
    # standard libjpeg decoder mis-colours -> `jpegli-decode`). None => use the
    # format default in REFERENCE_DECODERS.
    scoring_decoder: Optional[str] = None

    @property
    def is_variant(self) -> bool:
        return self.variant_kind is not None


class Tunable(BaseModel):
    """One knob an implementation exposes, sent to its binary via --param.

    Values travel on the wire as strings (e.g. "80", "1.0", "true", "444"); the
    binary's typed getter (param_u32/param_f32/param_bool/param_str) interprets
    them. `kind`/`min`/`max`/`choices` are advisory metadata for the orchestrator
    and reports, not enforced by the binary.
    """

    name: str
    kind: Literal["int", "float", "bool", "enum", "str"]
    default: str
    min: Optional[float] = None
    max: Optional[float] = None
    choices: Optional[list[str]] = None
    description: str = ""
    # When set, this knob IS read by the binary but is deliberately NOT varied by
    # the sweep (it stays pinned at its perf_preset/default). The reason is
    # surfaced verbatim in the generated tunables overview so every intentional
    # "we don't test this" decision lives in code. None = either swept
    # (the quality axis) or exercised via a `variant`.
    skip_reason: Optional[str] = None


class Variant(BaseModel):
    """A named secondary operating point of a base encoder: a fixed override of
    one or more non-quality knobs, layered on top of the schema's perf_preset.

    Each variant derives a distinct Implementation that REUSES the base binary
    (exactly like the hand-written ``libjxl-lossless-encode``) plus a derived
    schema, so it becomes its own series end-to-end — its own rate-distortion
    curve, BD-rate row, and Pareto candidacy — without polluting the base
    encoder's curve (every table groups by ``impl`` name). The quality
    axis is still swept *within* each variant, tracing a full curve at the fixed
    secondary setting."""

    # Short, grammar-safe tag (no ", ", " (", or "="); see `variant_impl_name`).
    tag: str
    # Knob -> fixed value, applied on top of perf_preset for this variant.
    overrides: Dict[str, str]
    description: str = ""
    # Override the format's reference decoder for scoring this variant's output
    # (propagated onto the derived Implementation). Needed for XYB, whose samples
    # a standard libjpeg decode cannot recover.
    scoring_decoder: Optional[str] = None
    # Whether this curated variant runs in the DEFAULT sweep (`--params variants`).
    # True → tagged `variant_kind="curated"` (default-on); False → registered but
    # tagged `variant_kind="oat"`, so it only surfaces under `--params all` /
    # `--full`. Lets us keep a hand-named/described variant (its tag, scoring
    # decoder, etc.) while demoting a universal knob-sweep out of the lean default.
    default_on: bool = True


class TunableSchema(BaseModel):
    """Declares the tunables an implementation honours, the single fixed
    operating point used by the *performance* suite, and (for lossy encoders) the
    knob + values swept by the *quality* suite to trace a rate-distortion curve.

    Keeping this in the orchestrator lets the per-binary harness stay dumb: it
    reads whatever --param keys it's handed and ignores the rest, while Python
    decides which keys to send for each suite.
    """

    # Every knob this implementation reads. May be empty (decoders, spng).
    params: list[Tunable] = []
    # The knob the quality suite sweeps. For a *lossy* encoder this traces a
    # size-vs-quality (rate-distortion) curve; for a *lossless* encoder (see
    # `lossless`) it is instead a compression-effort axis tracing size-vs-effort.
    # None for decoders and for knob-less encoders (spng, image-webp), which the
    # quality suite then runs at a single operating point.
    quality_axis: Optional[str] = None
    # Concrete quality-axis values the quality suite sweeps. Strings on
    # the wire, ordered low-quality -> high-quality (lossy) or low-effort ->
    # high-effort (lossless). Empty when quality_axis is None.
    quality_sweep: list[str] = []
    # The single fixed operating point the performance suite uses. param -> value.
    perf_preset: dict[str, str] = {}
    # True when this encoder's output is lossless (pixel-identical round-trip).
    # Such encoders have no rate-distortion tradeoff, so their quality-suite rows
    # are flagged and routed to the dedicated lossless
    # compression-efficiency view instead of the rate-distortion charts / BD-rate
    # / Pareto front. `quality_axis` (if set) is then an effort axis, not quality.
    lossless: bool = False
    # Curated secondary operating points run by default (--params variants): each
    # derives a distinct base@tag series. Empty for decoders, knob-less
    # encoders, and the derived variant schemas themselves.
    variants: list[Variant] = []
    # Library features this implementation deliberately does NOT wire as a knob at
    # all (so there is no `Tunable` to carry a `skip_reason`). (name, reason) pairs,
    # surfaced in the generated overview so the "intentionally skipped as
    # irrelevant" decisions live in code.
    skipped: list[Tuple[str, str]] = []

    def perf_params(self) -> Dict[str, str]:
        """Concrete params for the performance suite (the fixed preset)."""
        return dict(self.perf_preset)

    def quality_params(self, axis_value: str) -> Dict[str, str]:
        """Concrete params for one quality-suite operating point: the preset with
        the quality axis overridden to `axis_value`."""
        params = dict(self.perf_preset)
        if self.quality_axis is not None:
            params[self.quality_axis] = axis_value
        return params
