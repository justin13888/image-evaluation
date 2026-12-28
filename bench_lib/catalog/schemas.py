"""The settings of every encoder, the values that are swept, and its extra series."""

from typing import Dict, Literal, Optional, Tuple

from bench_lib.catalog.model import Implementation, Tunable, TunableSchema, Variant
from bench_lib.catalog.registry import IMPLEMENTATIONS

# ---------------------------------------------------------------------------
# Per-implementation tunable schemas.
#
# Each encoder declares the knobs it honours (sent to the binary via --param),
# the single fixed operating point used by the performance suite (`perf_preset`),
# and the `quality_axis` knob plus discrete `quality_sweep` values the quality
# suite steps through — a rate-distortion curve for lossy encoders, or
# a size-vs-effort curve for lossless ones (`lossless=True`). Lossless
# encoders with no knob (spng, image-webp) still declare `lossless=True` so they
# contribute a single operating point. Decoders and null binaries fall back to an
# empty schema via `schema_for`.
# ---------------------------------------------------------------------------

# Shared quality-axis sweeps (ordered low-quality -> high-quality). The ends reach
# past every range in analysis/tables.py on ordinary photos: a photo that a curve
# does not cover is left out of the comparison.
_JPEG_QUALITY_SWEEP = "5 10 20 30 40 50 60 70 80 85 90 95 98".split()


_WEBP_QUALITY_SWEEP = "5 10 20 30 40 50 60 70 80 90 95 98".split()


# WebP encoder effort/speed method (0=fast/larger .. 6=slow/smaller). Used as the
# effort axis for lossless VP8L.
_WEBP_METHOD_SWEEP = ["0", "1", "2", "3", "4", "5", "6"]


_AVIF_QUALITY_SWEEP = "10 20 30 40 50 60 70 80 90 95".split()


# JXL distance: higher distance = lower quality. Full *lossy* range from very low
# quality (20.0) down to near-lossless (0.1). Dense near the high-quality end
# (small distances), which is where the rate-distortion curve is most sensitive.
# distance 0 (true lossless) is a different encode mode (original profile, not
# XYB) and is exposed as the separate `libjxl-lossless-encode` variant instead of
# the tail of this lossy curve.
_JXL_DISTANCE_SWEEP = [
    "20.0",
    "15.0",
    "12.0",
    "10.0",
    "8.0",
    "6.0",
    "5.0",
    "4.0",
    "3.0",
    "2.0",
    "1.5",
    "1.0",
    "0.75",
    "0.5",
    "0.25",
    "0.1",
]


# Lossless effort/compression sweeps, ordered low-effort ->
# high-effort. For lossless encoders these trace size-vs-effort, not quality.
_PNG_ZLIB_SWEEP = [str(i) for i in range(10)]  # zlib level / effort 0-9


_IMAGE_PNG_COMPRESSION_SWEEP = ["fast", "default", "best"]  # image crate preset


_JXL_EFFORT_SWEEP = [str(i) for i in range(1, 10)]  # libjxl effort 1-9


_JIXEL_EFFORT_SWEEP = [str(i) for i in range(1, 8)]  # jixel UltraFast-ExtraSlow


# zenpng effort 0-200; sweep the named-preset points of the standard pipeline
# (None..Intense). 31+ needs the zopfli feature / runs minutes per MP, so it is
# left out of the swept range (still reachable via --param effort=N).
_ZENPNG_EFFORT_SWEEP = ["0", "1", "2", "7", "13", "17", "19", "22", "24"]


# oxipng optimization level -o 0..6 plus `max`; a curated subset of the axis
# (like the zenpng/libpng effort sweeps). Zopfli/interlace stay off here and are
# reached as `--full` variants (still settable via --param deflate/interlace).
_OXIPNG_LEVEL_SWEEP = ["0", "2", "4", "6", "max"]


# JPEG chroma + scan-order secondary operating points. These are
# universal knob sweeps: every JPEG encoder responds to them the same way (4:4:4
# = larger + sharper chroma; sequential = same pixels, different entropy coding),
# so they don't differentiate one encoder from another. All are demoted to the
# `--full` (`--params all`) tier via `default_on=False`; the lean default keeps
# only codec-signature variants (mozjpeg trellis, jpegli xyb, jxl modular). Each
# still surfaces under `--full`, tagged `variant_kind="oat"`, under these names.
_JPEG_444_VARIANT = Variant(
    tag="subsampling-444",
    overrides={"subsampling": "444"},
    description="4:4:4 (no chroma subsampling) vs the default 4:2:0",
    default_on=False,
)


_JPEG_SEQUENTIAL_VARIANT = Variant(
    tag="progressive-off",
    overrides={"progressive": "false"},
    description="Sequential (baseline) vs the default progressive scan",
    default_on=False,
)


# The two intermediate chroma modes, wired only for the perceptually-tuned
# encoders (jpegli, zenjpeg) that honour all four; near-duplicates of 4:2:2/4:2:0
# in RD terms, so likewise `--full`-only.
_JPEG_422_VARIANT = Variant(
    tag="subsampling-422",
    overrides={"subsampling": "422"},
    description="4:2:2 (horizontal chroma subsampling) vs the default 4:2:0",
    default_on=False,
)


_JPEG_440_VARIANT = Variant(
    tag="subsampling-440",
    overrides={"subsampling": "440"},
    description="4:4:0 (vertical chroma subsampling) vs the default 4:2:0",
    default_on=False,
)


def _jpeg_full_schema(variants: Optional[list["Variant"]] = None) -> "TunableSchema":
    """JPEG encoders exposing quality + progressive + chroma subsampling
    (libjpeg-turbo, mozjpeg, jpegli, jpeg-encoder, zenjpeg). `variants` selects the
    secondary series; defaults to the 4:4:4 chroma variant (which is `--full`-only,
    since chroma/progressive are universal knob sweeps demoted from the lean
    default — see the shared `_JPEG_*_VARIANT` constants)."""
    return TunableSchema(
        params=[
            Tunable(
                name="quality",
                kind="int",
                default="80",
                min=1,
                max=100,
                description="JPEG quality (1-100)",
            ),
            Tunable(
                name="progressive",
                kind="bool",
                default="true",
                description="Progressive (multi-scan) encoding",
            ),
            Tunable(
                name="subsampling",
                kind="enum",
                default="420",
                choices=["420", "444"],
                description="Chroma subsampling",
            ),
        ],
        quality_axis="quality",
        quality_sweep=_JPEG_QUALITY_SWEEP,
        perf_preset={"quality": "80", "progressive": "true", "subsampling": "420"},
        variants=[_JPEG_444_VARIANT] if variants is None else variants,
    )


def _mozjpeg_schema() -> "TunableSchema":
    """mozjpeg = the full JPEG schema plus mozjpeg's headline extension, trellis
    quantization (on by default; the meaningful test is turning it OFF)."""
    schema = _jpeg_full_schema(
        variants=[
            _JPEG_444_VARIANT,
            _JPEG_SEQUENTIAL_VARIANT,
            Variant(
                tag="trellis-off",
                overrides={"trellis": "false"},
                description="Disable mozjpeg trellis quantization (on by default)",
            ),
        ]
    )
    schema.params.append(
        Tunable(
            name="trellis",
            kind="bool",
            default="true",
            description="Trellis quantization (mozjpeg-specific; default on)",
        )
    )
    schema.perf_preset["trellis"] = "true"
    # mozjpeg-specific knobs we read about but deliberately do not sweep.
    schema.skipped = [
        ("optimize_scans", "irrelevant: scan-order micro-opt, not RD-relevant here"),
        ("dc_scan_opt_mode", "irrelevant: DC scan tuning, marginal vs quality"),
        ("base_quant_tbl_idx", "irrelevant: alternate quant tables, niche"),
    ]
    return schema


def _jpegli_schema() -> "TunableSchema":
    """jpegli's base curve runs in its native butteraugli DISTANCE mode
    (``quality_control=distance``), not the libjpeg-style integer-quality path.

    NOTABLE FINDING: distance mode traces the same quality-axis *range* and the
    same quality as integer-quality control (the quality axis still sweeps 1-100;
    jpegli maps each value through ``jpegli_quality_to_distance`` -> distance
    quantizer), but at MUCH lower encode+decode time. So the integer path is
    redundant as a default series — it is demoted to a ``--full`` OAT variant
    (``jpegli-encode@quality_control-quality``, auto-emitted since `distance` is
    now the base value), where the timing win can still be verified head-to-head.

    The one jpegli-specific curated variant that stays default-on is:
      color=xyb -> XYB perceptual colorspace (scored via jpegli-decode, since a
                   standard libjpeg decode mis-colours XYB) — jpegli's headline
                   mode and a genuinely distinct output/scoring path.
    Chroma (4:4:4/4:2:2/4:4:0) is `--full`-only (shared demoted constants)."""
    schema = _jpeg_full_schema(
        variants=[
            _JPEG_444_VARIANT,
            _JPEG_422_VARIANT,
            _JPEG_440_VARIANT,
            Variant(
                tag="xyb",
                overrides={"color": "xyb"},
                description="XYB perceptual colorspace (jpegli's headline mode)",
                scoring_decoder="jpegli-decode",
            ),
        ]
    )
    # Widen chroma to the full set jpegli's wrapper honours.
    for t in schema.params:
        if t.name == "subsampling":
            t.choices = ["420", "444", "422", "440"]
    schema.params.append(
        Tunable(
            name="quality_control",
            kind="enum",
            default="distance",
            choices=["quality", "distance"],
            description="Quality mapping: native butteraugli distance (base) vs "
            "libjpeg-style integer quality",
        )
    )
    schema.params.append(
        Tunable(
            name="color",
            kind="enum",
            default="ycbcr",
            choices=["ycbcr", "xyb"],
            description="Colorspace: YCbCr vs XYB perceptual",
        )
    )
    # Distance is the base operating point (faster at equal quality/range); the
    # integer-quality path becomes an OAT variant under `--full`.
    schema.perf_preset["quality_control"] = "distance"
    schema.perf_preset["color"] = "ycbcr"
    return schema


def _zenjpeg_schema() -> "TunableSchema":
    """zenjpeg (a pure-Rust jpegli port) exposes the shared JPEG knobs across all
    four chroma modes (all `--full`-only, as universal chroma sweeps). It carries
    no default-on curated variant — its differentiator is the base curve itself
    (see the distance note below). Two jpegli features are intentionally NOT
    surfaced at all:
      - distance quantization: zenjpeg's YCbCr quality is already mapped through
        jpegli's quality->distance formula, so its baseline IS the distance path
        (a separate variant would duplicate the base curve).
      - XYB: zenjpeg 0.8.4's XYB output does not round-trip to correct sRGB through
        any decoder wired here (jpegli's decoder rejects it; zenjpeg's own decoder
        does not invert XYB->sRGB), so it cannot be scored fairly. See
        docs/codecs.md."""
    schema = _jpeg_full_schema(
        variants=[_JPEG_444_VARIANT, _JPEG_422_VARIANT, _JPEG_440_VARIANT]
    )
    for t in schema.params:
        if t.name == "subsampling":
            t.choices = ["420", "444", "422", "440"]
    schema.skipped = [
        (
            "quality_control (distance)",
            "zenjpeg's YCbCr quality already maps via jpegli's "
            "quality->distance formula; a distance variant would duplicate the base",
        ),
        (
            "color (xyb)",
            "zenjpeg 0.8.4 XYB output does not round-trip to sRGB through any "
            "harness decoder; cannot be scored fairly (see docs/codecs.md)",
        ),
    ]
    return schema


def _gamut_jpeg_schema() -> "TunableSchema":
    """gamut-jpeg exposes the shared JPEG knobs across all four chroma modes, plus
    two of its own, each a default-on curated variant:
      quantization=trellis -> its other quantization pipeline: libjpeg's quality
                   scale with adaptive trellis, against the jpegli distance tables
                   and adaptive quantization of the base series.
      color=xyb -> XYB perceptual colorspace, scored via jpegli-decode like
                   jpegli's own XYB series. gamut has no adaptive quantization in
                   this mode, which jpegli-encode does use."""
    schema = _jpeg_full_schema(
        variants=[
            _JPEG_444_VARIANT,
            _JPEG_422_VARIANT,
            _JPEG_440_VARIANT,
            _JPEG_SEQUENTIAL_VARIANT,
            Variant(
                tag="trellis",
                overrides={"quantization": "trellis"},
                description="libjpeg quality scale + adaptive trellis vs the "
                "jpegli-style base",
            ),
            Variant(
                tag="xyb",
                overrides={"color": "xyb"},
                description="XYB perceptual colorspace, without adaptive quantization",
                scoring_decoder="jpegli-decode",
            ),
        ]
    )
    for t in schema.params:
        if t.name == "subsampling":
            t.choices = ["420", "444", "422", "440"]
    schema.params += [
        Tunable(
            name="quantization",
            kind="enum",
            default="jpegli",
            choices=["jpegli", "trellis"],
            description="jpegli distance tables + adaptive quantization (base) vs "
            "libjpeg quality scale + adaptive trellis",
        ),
        Tunable(
            name="color",
            kind="enum",
            default="ycbcr",
            choices=["ycbcr", "xyb"],
            description="Colorspace: YCbCr vs XYB perceptual",
        ),
    ]
    schema.perf_preset["quantization"] = "jpegli"
    schema.perf_preset["color"] = "ycbcr"
    return schema


def _avif_schema(
    support_444: bool = True, support_tune: bool = False, svt_tune: bool = False
) -> "TunableSchema":
    """AVIF encoders via libavif (libavif, svt-av1) share a 0-100 quality knob plus
    a speed preset and chroma format. `speed` is a quality/throughput trade left to
    the performance overlay; 4:4:4 chroma is a `--full`-only secondary series (a
    universal chroma sweep, demoted from the lean default).

    `support_444=False` restricts the encoder to 4:2:0 only and drops the 4:4:4
    series — SVT-AV1 (`Svt[error]: Only support 420 now`) rejects any other chroma
    format, so exposing the variant would just produce guaranteed-failing runs.

    `support_tune=True` (libaom backend only) exposes libaom's `--tune`. The base
    series pins `tune=iq` explicitly — libavif already picks it by default for
    lossy YUV stills on libaom >= 3.13, but pinning it keeps the baseline from
    shifting silently on a libavif/libaom bump. `ssim` (libavif's pre-1.3 default)
    is a default-on comparison; `ssimulacra2` and `psnr` are `--full` only. Only
    `iq` gets libavif's IQ-specific quality->QP table, so equal `quality` values
    are not equal QPs across tunes: compare the series as RD curves."""
    params = [
        Tunable(
            name="quality",
            kind="int",
            default="65",
            min=0,
            max=100,
            description="AVIF quality (0-100)",
        ),
        Tunable(
            name="speed",
            kind="int",
            default="6",
            min=0,
            max=10,
            skip_reason="speed is a quality/throughput trade — covered by the "
            "performance overlay, not a default RD series",
        ),
        Tunable(
            name="yuv",
            kind="enum",
            default="420",
            choices=["420", "444"] if support_444 else ["420"],
            description="Chroma subsampling (YUV format)",
        ),
    ]
    perf_preset = {"quality": "65", "speed": "6", "yuv": "420"}
    variants = []
    if support_444:
        variants.append(
            Variant(
                tag="yuv-444",
                overrides={"yuv": "444"},
                description="4:4:4 (no chroma subsampling) vs the default 4:2:0",
                default_on=False,  # universal chroma sweep -> `--full` only
            )
        )
    skipped = [
        (
            "codec-specific-options",
            "deferred: aom/svt keys ("
            "aq-mode/sharpness/denoise) via "
            "avifEncoderSetCodecSpecificOption are backend- and "
            "version-specific; tracked for follow-up",
        ),
        (
            "tiling",
            "irrelevant: tileRowsLog2/tileColsLog2 affect parallelism, not RD",
        ),
        ("min/maxQuantizer", "deprecated by libavif in favour of `quality`"),
    ]
    if svt_tune:
        params.append(
            Tunable(
                name="tune",
                kind="enum",
                default="psnr",
                choices=["psnr", "ssim", "iq", "ms-ssim"],
                description="SVT-AV1 tuning (--tune)",
            )
        )
        perf_preset["tune"] = "psnr"
        variants.append(
            Variant(
                tag="tune-iq",
                overrides={"tune": "iq"},
                description="SVT-AV1's still-image tune vs its default, psnr",
                default_on=True,
            )
        )
    if support_tune:
        params.append(
            Tunable(
                name="tune",
                kind="enum",
                default="iq",
                choices=["iq", "ssim", "ssimulacra2", "psnr"],
                description="libaom tuning metric (--tune)",
            )
        )
        perf_preset["tune"] = "iq"
        variants += [
            Variant(
                tag="tune-ssim",
                overrides={"tune": "ssim"},
                description="libaom tune=ssim (libavif's pre-1.3 default) vs "
                "the tune=iq base",
                default_on=True,  # codec-signature: the still-image tune shift
            ),
            Variant(
                tag="tune-ssimulacra2",
                overrides={"tune": "ssimulacra2"},
                description="libaom tune=ssimulacra2 (IQ's tool set, no adaptive "
                "sharpness, fine-tuned for SSIMULACRA2)",
                default_on=False,
            ),
            Variant(
                tag="tune-psnr",
                overrides={"tune": "psnr"},
                description="libaom tune=psnr (libaom's own default, MSE reference)",
                default_on=False,
            ),
        ]
        skipped.append(
            (
                "tune (vmaf*/butteraugli)",
                "unavailable: needs libaom built with CONFIG_TUNE_VMAF / "
                "CONFIG_TUNE_BUTTERAUGLI plus external libvmaf / libjxl",
            )
        )
    return TunableSchema(
        params=params,
        quality_axis="quality",
        quality_sweep=_AVIF_QUALITY_SWEEP,
        perf_preset=perf_preset,
        variants=variants,
        skipped=skipped,
    )


TUNABLE_SCHEMAS: Dict[str, "TunableSchema"] = {
    # --- JPEG ---
    # libjpeg-turbo has no codec-signature knob, so it carries no default-on
    # variant; its 4:4:4 + sequential series are `--full`-only (shared demoted
    # constants). It still enumerates them so they surface under --full.
    "libjpeg-turbo-encode": _jpeg_full_schema(
        variants=[_JPEG_444_VARIANT, _JPEG_SEQUENTIAL_VARIANT]
    ),
    "mozjpeg-encode": _mozjpeg_schema(),
    "jpegli-encode": _jpegli_schema(),
    "jpeg-encoder-encode": _jpeg_full_schema(),
    "image-jpeg-encode": TunableSchema(
        params=[
            Tunable(name="quality", kind="int", default="80", min=1, max=100),
        ],
        quality_axis="quality",
        quality_sweep=_JPEG_QUALITY_SWEEP,
        perf_preset={"quality": "80"},
    ),
    "gamut-jpeg-encode": _gamut_jpeg_schema(),
    # zenjpeg exposes quality + progressive + chroma subsampling, like the other
    # full-featured JPEG encoders.
    "zenjpeg-encode": _zenjpeg_schema(),
    # --- WEBP ---
    "libwebp-encode": TunableSchema(
        params=[
            Tunable(name="quality", kind="float", default="75", min=0, max=100),
            Tunable(
                name="method",
                kind="int",
                default="4",
                min=0,
                max=6,
                skip_reason="effort/speed knob — covered by the performance overlay, "
                "not a default RD series",
            ),
            Tunable(
                name="lossless",
                kind="bool",
                default="false",
                skip_reason="mode toggle: lossless WebP is a distinct pipeline "
                "(see image-webp-encode), not a knob on the lossy RD curve",
            ),
        ],
        quality_axis="quality",
        quality_sweep=_WEBP_QUALITY_SWEEP,
        perf_preset={"quality": "75", "method": "4", "lossless": "false"},
        skipped=[
            (
                "filter/sns/segments/near_lossless/use_sharp_yuv/preprocessing",
                "irrelevant: large WebPConfig tail with low RD value vs quality; "
                "alpha/target-size knobs N/A for opaque RGB / deterministic runs",
            )
        ],
    ),
    # image-webp encodes lossless WebP only (crate limitation) and exposes no
    # knob, so it has no rate-distortion curve. Flagged lossless so it
    # contributes one operating point to the lossless compression-efficiency view.
    "image-webp-encode": TunableSchema(lossless=True),
    # gamut-webp lossy VP8: quality (0-100) + libwebp's effort method (0-6).
    "gamut-webp-encode": TunableSchema(
        params=[
            Tunable(name="quality", kind="int", default="75", min=0, max=100),
            Tunable(name="method", kind="int", default="4", min=0, max=6),
        ],
        quality_axis="quality",
        quality_sweep=_WEBP_QUALITY_SWEEP,
        perf_preset={"quality": "75", "method": "4"},
    ),
    # gamut-webp lossless VP8L: quality is the search budget, pinned to its maximum;
    # the swept axis is the encoder `method` (effort).
    "gamut-webp-lossless-encode": TunableSchema(
        params=[
            Tunable(name="quality", kind="int", default="100", min=0, max=100),
            Tunable(name="method", kind="int", default="4", min=0, max=6),
        ],
        quality_axis="method",
        quality_sweep=_WEBP_METHOD_SWEEP,
        perf_preset={"quality": "100", "method": "4"},
        lossless=True,
    ),
    # zenwebp lossy VP8: quality (0-100) + speed/quality method (0-6).
    "zenwebp-encode": TunableSchema(
        params=[
            Tunable(name="quality", kind="float", default="75", min=0, max=100),
            Tunable(name="method", kind="int", default="4", min=0, max=6),
        ],
        quality_axis="quality",
        quality_sweep=_WEBP_QUALITY_SWEEP,
        perf_preset={"quality": "75", "method": "4"},
    ),
    # zenwebp lossless VP8L: pixel-identical; quality is pinned high (max entropy
    # reduction) and the swept axis is the encoder `method` (effort).
    "zenwebp-lossless-encode": TunableSchema(
        params=[
            Tunable(name="quality", kind="float", default="100", min=0, max=100),
            Tunable(name="method", kind="int", default="4", min=0, max=6),
        ],
        quality_axis="method",
        quality_sweep=_WEBP_METHOD_SWEEP,
        perf_preset={"quality": "100", "method": "4"},
        lossless=True,
    ),
    # libwebp lossless VP8L: same binary as libwebp-encode with the `lossless` flag
    # pinned on. Quality is pinned high and the swept axis is the encoder `method`
    # (effort), tracing size-vs-effort; it also feeds the VP8L decode path of the
    # decoder sweep. `lossless` is pinned in perf_preset so the binary
    # actually receives `--param lossless=true` (only preset keys are emitted).
    "libwebp-lossless-encode": TunableSchema(
        params=[
            Tunable(name="quality", kind="float", default="100", min=0, max=100),
            Tunable(name="method", kind="int", default="4", min=0, max=6),
            Tunable(
                name="lossless",
                kind="bool",
                default="true",
                skip_reason="pinned on: this series IS the lossless VP8L pipeline "
                "(lossless=false would just duplicate libwebp-encode's lossy VP8)",
            ),
        ],
        quality_axis="method",
        quality_sweep=_WEBP_METHOD_SWEEP,
        perf_preset={"quality": "100", "method": "4", "lossless": "true"},
        lossless=True,
    ),
    # --- AVIF ---
    "rav1e-encode": TunableSchema(
        params=[
            Tunable(
                name="quality",
                kind="int",
                default="65",
                min=0,
                max=100,
                description="AVIF quality 0-100 (mapped to rav1e quantizer)",
            ),
            Tunable(
                name="speed",
                kind="int",
                default="6",
                min=0,
                max=10,
                skip_reason="speed is a quality/throughput trade — covered by the "
                "performance overlay, not a default RD series",
            ),
            Tunable(name="chroma", kind="enum", default="420", choices=["420", "444"]),
        ],
        quality_axis="quality",
        quality_sweep=_AVIF_QUALITY_SWEEP,
        perf_preset={"quality": "65", "speed": "6", "chroma": "420"},
        variants=[
            Variant(
                tag="chroma-444",
                overrides={"chroma": "444"},
                description="4:4:4 (no chroma subsampling) vs the default 4:2:0",
                default_on=False,  # universal chroma sweep -> `--full` only
            )
        ],
        skipped=[
            (
                "tune",
                "deferred: Psnr-vs-Psychovisual tuning entangles the IQA metric choice",
            ),
            ("tiling", "irrelevant: tile_rows/tile_cols affect parallelism, not RD"),
            (
                "film_grain",
                "deferred: needs calibrated noise params (TODO in encode.rs)",
            ),
        ],
    ),
    # gamut-avif: quality (0-100) + its four effort presets. 4:2:0 and effort 2 are
    # the library's lossy defaults.
    "gamut-avif-encode": TunableSchema(
        params=[
            Tunable(name="quality", kind="int", default="65", min=0, max=100),
            Tunable(
                name="effort",
                kind="int",
                default="2",
                min=0,
                max=3,
                description="gamut-avif effort preset (0 fastest .. 3 smallest)",
            ),
            Tunable(name="chroma", kind="enum", default="420", choices=["420", "444"]),
        ],
        quality_axis="quality",
        quality_sweep=_AVIF_QUALITY_SWEEP,
        perf_preset={"quality": "65", "effort": "2", "chroma": "420"},
        variants=[
            Variant(
                tag="chroma-444",
                overrides={"chroma": "444"},
                description="4:4:4 (no chroma subsampling) vs the default 4:2:0",
                default_on=False,  # universal chroma sweep -> `--full` only
            )
        ],
        skipped=[
            (
                "tiling",
                "irrelevant: tiles affect parallelism, not RD; off by default, as "
                "in libavif",
            ),
            (
                "lossless",
                "deferred: no other AVIF encoder here has a lossless series to "
                "compare with",
            ),
        ],
    ),
    # libaom backend: exposes --tune (iq base + ssim/ssimulacra2/psnr series).
    "libavif-encode": _avif_schema(support_tune=True),
    # SVT-AV1 only encodes YUV 4:2:0 ("Svt[error]: Only support 420 now"), so it
    # gets the AVIF schema without the 4:4:4 chroma series. It stays on its own
    # default tune, with its still-image mode as a second series: libavif already
    # picks the still-image mode for libaom, so showing only this one would be unfair.
    "svt-av1-encode": _avif_schema(support_444=False, svt_tune=True),
    # --- JXL ---
    # Issue #4 explicitly calls out JXL "progressive decoding and various quality
    # constraint settings". libjxl-encode wires the encode-side levers
    # (progressive AC, modular mode, plus responsive/progressive-DC/decoding-speed)
    # via JxlEncoderFrameSettingsSetOption; `progressive` and `modular` get curated
    # variant series, the rest are wired-but-documented-skipped to bound the PR.
    "libjxl-encode": TunableSchema(
        params=[
            Tunable(
                name="distance",
                kind="float",
                default="1.0",
                min=0.0,
                max=25.0,
                description="Butteraugli distance; 0 = lossless",
            ),
            Tunable(name="effort", kind="int", default="7", min=1, max=9),
            Tunable(
                name="progressive",
                kind="enum",
                default="-1",
                choices=["-1", "0", "1"],
                description="Spectral progressive AC (-1 auto / 0 off / 1 on)",
            ),
            Tunable(
                name="modular",
                kind="enum",
                default="-1",
                choices=["-1", "0", "1"],
                description="Force modular(1)/VarDCT(0) encoding; -1 = encoder chooses",
            ),
            Tunable(
                name="responsive",
                kind="enum",
                default="-1",
                choices=["-1", "0", "1"],
                skip_reason="irrelevant: modular-mode progressive; not RD-relevant "
                "for VarDCT photos",
            ),
            Tunable(
                name="progressive_dc",
                kind="enum",
                default="-1",
                choices=["-1", "0", "1", "2"],
                skip_reason="irrelevant: low-res DC passes barely move final size",
            ),
            Tunable(
                name="decoding_speed",
                kind="int",
                default="0",
                min=0,
                max=4,
                skip_reason="irrelevant: trades density for decode speed, scored on "
                "the encode side here",
            ),
        ],
        quality_axis="distance",
        quality_sweep=_JXL_DISTANCE_SWEEP,
        perf_preset={"distance": "1.0", "effort": "7"},
        variants=[
            Variant(
                tag="progressive-on",
                overrides={"progressive": "1"},
                description="Spectral progressive AC enabled",
                default_on=False,  # small RD impact (streaming semantics) -> `--full`
            ),
            Variant(
                tag="modular-on",
                overrides={"modular": "1"},
                description="Force modular-mode encoding",
            ),
        ],
        skipped=[
            (
                "epf/gaborish/photon_noise/dots/patches",
                "irrelevant: long-tail VarDCT artefact controls; the named "
                "progressive/modular levers cover the issue's intent",
            ),
            (
                "color_transform",
                "irrelevant: XYB is the correct high-quality lossy path",
            ),
        ],
    ),
    # Lossless libjxl: distance pinned to 0 (true-lossless path, original profile
    # not XYB). Its quality-suite axis is *effort*: a size-vs-effort
    # sweep feeding the lossless compression-efficiency view, not the JXL
    # rate-distortion curve.
    "libjxl-lossless-encode": TunableSchema(
        params=[
            Tunable(
                name="distance",
                kind="float",
                default="0.0",
                min=0.0,
                max=0.0,
                description="Butteraugli distance pinned to 0 (lossless)",
            ),
            Tunable(name="effort", kind="int", default="7", min=1, max=9),
        ],
        quality_axis="effort",
        quality_sweep=_JXL_EFFORT_SWEEP,
        perf_preset={"distance": "0.0", "effort": "7"},
        lossless=True,
        skipped=[
            (
                "progressive/modular/responsive/decoding_speed",
                "wired in the shared libjxl binary but exercised only by the lossy "
                "libjxl-encode series; the lossless path uses encoder defaults",
            )
        ],
    ),
    # gamut-jxl wraps the same libjxl release as vendor/libjxl, so its series shows
    # what the binding costs or changes, not a different encoder.
    "gamut-jxl-encode": TunableSchema(
        params=[
            Tunable(name="distance", kind="float", default="1.0", min=0.0, max=25.0),
            Tunable(name="effort", kind="int", default="7", min=1, max=10),
            Tunable(
                name="modular",
                kind="enum",
                default="-1",
                choices=["-1", "0", "1"],
                skip_reason="same libjxl knob as libjxl-encode, which carries the "
                "modular series",
            ),
        ],
        quality_axis="distance",
        quality_sweep=_JXL_DISTANCE_SWEEP,
        perf_preset={"distance": "1.0", "effort": "7"},
    ),
    "gamut-jxl-lossless-encode": TunableSchema(
        params=[
            Tunable(
                name="distance",
                kind="float",
                default="0.0",
                min=0.0,
                max=0.0,
                description="Butteraugli distance pinned to 0 (lossless)",
            ),
            Tunable(name="effort", kind="int", default="7", min=1, max=10),
        ],
        quality_axis="effort",
        quality_sweep=_JXL_EFFORT_SWEEP,
        perf_preset={"distance": "0.0", "effort": "7"},
        lossless=True,
    ),
    # jixel names its speeds; `effort` numbers them 1 (UltraFast) to 7 (ExtraSlow).
    # Its default is Fast, so 3. The steps do not match libjxl's 1-9.
    "jixel-encode": TunableSchema(
        params=[
            Tunable(
                name="distance",
                kind="float",
                default="1.0",
                min=0.0,
                max=25.0,
                description="Butteraugli distance; 0 = lossless",
            ),
            Tunable(
                name="effort",
                kind="int",
                default="3",
                min=1,
                max=7,
                description="jixel speed (1 UltraFast .. 3 Fast .. 7 ExtraSlow)",
            ),
        ],
        quality_axis="distance",
        quality_sweep=_JXL_DISTANCE_SWEEP,
        perf_preset={"distance": "1.0", "effort": "3"},
        skipped=[
            (
                "arbiter (cvvdp)",
                "deferred: tunes for ColorVideoVDP instead of the default "
                "SSIMULACRA2; the default is what most users get",
            ),
            (
                "progressive/progressive_dc/group_order",
                "irrelevant: streaming order, which costs some size and is off by "
                "default",
            ),
            (
                "patches/splines/dots/ink_layer/vector_layers/crop_frames/lossy_modular",
                "irrelevant: content tools, mostly for text and drawings; left as "
                "each speed sets them",
            ),
            ("grain", "irrelevant: synthetic noise, off by default"),
        ],
    ),
    "jixel-lossless-encode": TunableSchema(
        params=[
            Tunable(
                name="distance",
                kind="float",
                default="0.0",
                min=0.0,
                max=0.0,
                description="Pinned to 0 (lossless)",
            ),
            Tunable(
                name="effort",
                kind="int",
                default="3",
                min=1,
                max=7,
                description="jixel speed (1 UltraFast .. 3 Fast .. 7 ExtraSlow)",
            ),
        ],
        quality_axis="effort",
        quality_sweep=_JIXEL_EFFORT_SWEEP,
        perf_preset={"distance": "0.0", "effort": "3"},
        lossless=True,
        skipped=[
            (
                "decoding_speed",
                "irrelevant: trades density for decode speed, scored on the "
                "encode side here",
            ),
            ("near_lossless", "irrelevant: not lossless"),
        ],
    ),
    "zune-jpegxl-encode": TunableSchema(
        # Lossless only: the crate ignores EncoderOptions' quality. Its effort runs
        # 0-127, unlike libjxl's 1-9.
        params=[Tunable(name="effort", kind="int", default="4", min=0, max=127)],
        quality_axis="effort",
        quality_sweep=["0", "4", "16", "64", "127"],
        perf_preset={"effort": "4"},
        lossless=True,
    ),
    # --- PNG (lossless: the swept axis is compression *effort*, not quality;
    # rows feed the lossless compression-efficiency view) ---
    "image-png-encode": TunableSchema(
        params=[
            Tunable(
                name="compression",
                kind="enum",
                default="default",
                choices=["fast", "default", "best"],
            ),
            Tunable(
                name="filter",
                kind="enum",
                default="adaptive",
                choices=["none", "sub", "up", "avg", "paeth", "adaptive"],
            ),
        ],
        quality_axis="compression",
        quality_sweep=_IMAGE_PNG_COMPRESSION_SWEEP,
        perf_preset={"compression": "default", "filter": "adaptive"},
        lossless=True,
        variants=[
            Variant(
                tag="filter-none",
                overrides={"filter": "none"},
                description="No row filtering vs the default adaptive filter",
                default_on=False,  # universal filter knob -> `--full` only
            )
        ],
    ),
    # zune-png 0.5.x encoder emits STORED (uncompressed) DEFLATE blocks via zune-inflate
    # (no compression impl yet) and ignores effort, so there is no compression-efficiency
    # sweep -- it contributes one honest lossless operating point (~24 bpp).
    "zune-png-encode": TunableSchema(lossless=True),
    # gamut-png: lossless; the swept axis is its 0-3 effort preset (default 1).
    "gamut-png-encode": TunableSchema(
        params=[
            Tunable(
                name="effort",
                kind="int",
                default="1",
                min=0,
                max=3,
                description="gamut-png effort preset (0 fast .. 3 smallest)",
            )
        ],
        quality_axis="effort",
        quality_sweep=["0", "1", "2", "3"],
        perf_preset={"effort": "1"},
        lossless=True,
    ),
    # zenpng: lossless; the swept axis is its 0-200 compression effort. Default 13
    # is the `Balanced` preset. Filter selection is automatic (no knob).
    "zenpng-encode": TunableSchema(
        params=[
            Tunable(
                name="effort",
                kind="int",
                default="13",
                min=0,
                max=200,
                description="zenpng compression effort (0-200)",
            )
        ],
        quality_axis="effort",
        quality_sweep=_ZENPNG_EFFORT_SWEEP,
        perf_preset={"effort": "13"},
        lossless=True,
    ),
    # oxipng: lossless; the swept axis is its optimization level (-o 0..6, max) with
    # the fast libdeflate backend. Default -o 2 matches oxipng's own default. The
    # Zopfli backend (~10-50x slower) and Adam7 interlacing are demoted to `--full`:
    # the explicit `@zopfli` variant gives a clean tag (and pre-empts the auto OAT),
    # while `interlace` auto-expands to `oxipng-encode@interlace-true`.
    "oxipng-encode": TunableSchema(
        params=[
            Tunable(
                name="level",
                kind="enum",
                default="2",
                choices=["0", "1", "2", "3", "4", "5", "6", "max"],
                description="oxipng optimization level (-o 0..6, max)",
            ),
            Tunable(
                name="deflate",
                kind="enum",
                default="libdeflate",
                choices=["libdeflate", "zopfli"],
                description="DEFLATE backend (zopfli = max compression, very slow)",
            ),
            Tunable(
                name="interlace",
                kind="bool",
                default="false",
                description="Adam7 interlacing",
            ),
        ],
        quality_axis="level",
        quality_sweep=_OXIPNG_LEVEL_SWEEP,
        perf_preset={"level": "2", "deflate": "libdeflate", "interlace": "false"},
        lossless=True,
        variants=[
            Variant(
                tag="zopfli",
                overrides={"deflate": "zopfli"},
                description="Zopfli DEFLATE backend (max compression, ~10-50x slower)",
                default_on=False,  # slow -> `--full` only (also de-dups the OAT)
            ),
        ],
    ),
    "libpng-encode": TunableSchema(
        params=[Tunable(name="compression", kind="int", default="6", min=0, max=9)],
        quality_axis="compression",
        quality_sweep=_PNG_ZLIB_SWEEP,
        perf_preset={"compression": "6"},
        lossless=True,
    ),
    # spng exposes no compression control, so it has no effort axis; flagged
    # lossless so it still contributes a single operating point.
    "spng-encode": TunableSchema(lossless=True),
}


def schema_for(impl_name: str) -> "TunableSchema":
    """Tunable schema for an implementation; an empty schema (no knobs, no
    quality axis, not lossless) for decoders and null binaries. Knob-less
    lossless encoders (spng, image-webp) carry an explicit `lossless=True`
    schema so they are still picked up by the quality suite."""
    return TUNABLE_SCHEMAS.get(impl_name, TunableSchema())


# Decoders take no params in this harness (they consume the bitstream as-is and
# are scored vs the format's golden decoder), so library decode knobs that exist
# but are intentionally not exercised live here, surfaced in the overview. Keyed
# by decoder impl name; only entries worth calling out are listed.
DECODER_SKIP_NOTES: Dict[str, list[Tuple[str, str]]] = {
    "libjxl-decode": [
        (
            "progressive decode",
            "out of scope: the harness scores full-decode fidelity vs golden; "
            "partial/progressive-decode quality needs a different rig",
        ),
    ],
    "dav1d-decode": [
        (
            "apply_grain / inloop_filters",
            "conformance/post-processing, not a fidelity knob here",
        ),
    ],
    "rav1d-decode": [
        (
            "apply_grain / inloop_filters",
            "conformance/post-processing, not a fidelity knob here",
        ),
    ],
    "libgav1-decode": [
        ("post_filter_mask", "post-processing, not a fidelity knob here"),
    ],
    "libwebp-decode": [
        (
            "no_fancy_upsampling / dithering",
            "post-processing, not core decode fidelity",
        ),
    ],
    "libjpeg-turbo-decode": [
        (
            "dct_method / fancy_upsampling",
            "output forced to 8-bit RGB; scored vs golden",
        ),
    ],
}


def variant_impl_name(base: str, tag: str) -> str:
    """Series name for a derived secondary-knob variant: ``base@tag``.

    The ``@`` / ``-`` are safe in the impl-name slot of ``BenchmarkTask.name()``,
    which ``scaling._parse_command_name`` recovers by splitting on the first
    ``" ("`` then ``", "``. Assert the grammar so a bad tag fails loudly at import
    rather than silently corrupting a parsed metric row."""
    name = f"{base}@{tag}"
    assert ", " not in name and " (" not in name and "=" not in name, (
        f"variant name {name!r} would break command-name parsing"
    )
    return name


def _derive_variant(
    base: "Implementation",
    schema: "TunableSchema",
    tag: str,
    overrides: Dict[str, str],
    kind: Literal["curated", "oat"],
    scoring_decoder: Optional[str] = None,
) -> None:
    """Register one derived variant: an Implementation reusing the base binary plus
    a schema with `overrides` folded into perf_preset. Idempotent per derived name
    (so a curated variant and an identical OAT one don't double-register).
    `scoring_decoder` (from the curated Variant) overrides the format decoder used
    to score this variant's output."""
    vname = variant_impl_name(base.name, tag)
    if vname in TUNABLE_SCHEMAS:
        return
    IMPLEMENTATIONS.append(
        base.model_copy(
            update={
                "name": vname,
                "variant_kind": kind,
                "scoring_decoder": scoring_decoder,
            }
        )
    )
    TUNABLE_SCHEMAS[vname] = schema.model_copy(
        update={
            "perf_preset": {**schema.perf_preset, **overrides},
            "variants": [],
            "skipped": [],
        }
    )


# A faster and a slower setting for every lossy encoder that has a speed knob; its
# usual setting is the base series. Each is a full series, so speed is compared
# at equal quality instead of at an equal quality *number*.
EFFORT_LEVELS: Dict[str, Tuple[str, Tuple[str, str]]] = {
    "libavif-encode": ("speed", ("9", "3")),
    "svt-av1-encode": ("speed", ("9", "3")),
    "rav1e-encode": ("speed", ("9", "3")),
    "gamut-avif-encode": ("effort", ("0", "3")),
    "libjxl-encode": ("effort", ("4", "9")),
    "gamut-jxl-encode": ("effort", ("4", "9")),
    "jixel-encode": ("effort", ("2", "6")),
    "libwebp-encode": ("method", ("1", "6")),
    "gamut-webp-encode": ("method", ("1", "6")),
    "zenwebp-encode": ("method", ("1", "6")),
}


for _name, (_knob, _levels) in EFFORT_LEVELS.items():
    _schema = TUNABLE_SCHEMAS[_name]
    TUNABLE_SCHEMAS[_name] = _schema.model_copy(
        update={
            "variants": [
                *_schema.variants,
                *(
                    Variant(
                        tag=f"{_knob}-{level}",
                        overrides={_knob: level},
                        description=f"{'faster' if level == _levels[0] else 'slower'} "
                        f"than the usual {_knob} {_schema.perf_preset[_knob]}",
                    )
                    for level in _levels
                ),
            ]
        }
    )


def is_effort_series(name: str) -> bool:
    """Whether a series only differs from its base encoder in speed."""
    base, _, tag = name.partition("@")
    return base in EFFORT_LEVELS and tag.rpartition("-")[0] == EFFORT_LEVELS[base][0]


def _expand_variants() -> None:
    """Append derived secondary-knob series to IMPLEMENTATIONS + TUNABLE_SCHEMAS.

    For every base encoder schema: (1) its curated ``variants`` (run by default,
    ``--params variants``); then (2) a one-at-a-time (OAT) expansion of every
    enum/bool non-axis knob that is NOT documented-skipped, to each of its other
    values (``--params all``), skipping any override already covered by a curated
    variant. Each derived entry reuses the base binary (like the hand-written
    ``libjxl-lossless-encode``) and carries a distinct name, so it becomes its own
    series end-to-end without touching the code that shows results."""
    base_impls = {i.name: i for i in IMPLEMENTATIONS if not i.is_variant}
    for base_name, schema in list(TUNABLE_SCHEMAS.items()):
        base = base_impls.get(base_name)
        if base is None:
            continue
        seen: set = set()
        for v in schema.variants:
            # Adding the override to `seen` regardless of default_on stops the OAT
            # loop below from re-registering a demoted variant under a different
            # tag (e.g. `progressive-off` vs `progressive-false`).
            seen.add(frozenset(v.overrides.items()))
            _derive_variant(
                base,
                schema,
                v.tag,
                v.overrides,
                "curated" if v.default_on else "oat",
                v.scoring_decoder,
            )
        for p in schema.params:
            if (
                p.name == schema.quality_axis
                or p.skip_reason is not None
                or p.kind not in ("enum", "bool")
            ):
                continue  # axis / documented-skip / non-categorical → not OAT-expanded
            base_val = schema.perf_preset.get(p.name, p.default)
            values = ["true", "false"] if p.kind == "bool" else (p.choices or [])
            for val in values:
                ov = {p.name: val}
                if val == base_val or frozenset(ov.items()) in seen:
                    continue
                seen.add(frozenset(ov.items()))
                _derive_variant(base, schema, f"{p.name}-{val}", ov, "oat")


_expand_variants()


# Self-consistency: every declared schema must name a real implementation, and a
# declared quality axis must appear in that schema's params + have sweep values.
assert set(TUNABLE_SCHEMAS) <= {i.name for i in IMPLEMENTATIONS}, (
    "TUNABLE_SCHEMAS names an unknown implementation"
)


for _name, _schema in TUNABLE_SCHEMAS.items():
    if _schema.quality_axis is not None:
        assert _schema.quality_axis in {p.name for p in _schema.params}, (
            f"{_name}: quality_axis '{_schema.quality_axis}' not in params"
        )
        assert _schema.quality_sweep, f"{_name}: quality_axis set but empty sweep"
    # A knob-less encoder with no quality axis only enters the quality suite when
    # it is flagged lossless (single operating point); otherwise it is skipped.
    if _schema.quality_axis is None and _schema.quality_sweep:
        raise AssertionError(f"{_name}: quality_sweep set but no quality_axis")


# Operating-point label for a lossless encoder's single point (no swept axis),
# e.g. spng / image-webp. Grammar-safe like `quality_label` (no ", " or "=").
LOSSLESS_LABEL = "lossless"


def quality_label(axis: str, value: str) -> str:
    """Grammar-safe operating-point label for one quality-sweep step, e.g.
    ``quality-80`` or ``distance-1.0``. Never contains ``", "`` or ``"="``."""
    return f"{axis}-{value}"
