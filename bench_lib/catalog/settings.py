"""The settings of every codec. Written by ``./bench docs``; do not edit.

Names, values and limits come from each program's ``--describe``. Descriptions are
the library's own."""

from typing import Annotated, Literal

from pydantic import Field

from bench_lib.catalog.model import Settings as _Settings


class NullCppDecode(_Settings):
    codec: Literal["null-cpp-decode"] = "null-cpp-decode"


class NullCppEncode(_Settings):
    codec: Literal["null-cpp-encode"] = "null-cpp-encode"


class NullRustDecode(_Settings):
    codec: Literal["null-rust-decode"] = "null-rust-decode"


class NullRustEncode(_Settings):
    codec: Literal["null-rust-encode"] = "null-rust-encode"


class GamutJpegEncode(_Settings):
    codec: Literal["gamut-jpeg-encode"] = "gamut-jpeg-encode"
    quality: int | None = Field(
        default=None,
        ge=1,
        le=100,
        description="Sets the quality, **clamped** to 1..=100 (higher is better/larger). Quality 50 uses the Annex K tables verbatim; 100 uses all-1 tables. Clamping (rather than rejecting) matches libjpeg's jpeg_set_quality.",
    )
    jpegli: bool | None = Field(
        default=None,
        description="Selects jpegli's quality control: the quantization tables jpegli_set_distance builds for the JpegliConfig's butteraugli distance, instead of the quality-scaled Annex K tables of Self::with_quality.",
    )
    adaptive_quantization: bool | None = Field(
        default=None,
        description="Selects jpegli's adaptive quantization (jpegli_enable_adaptive_quantization, on by default in cjpegli): the coefficients come from jpegli's own pipeline — float colour conversion and box downsampling, its float DCT, and a per-coefficient …",
    )
    standard_tables: bool | None = Field(
        default=None,
        description="Selects jpegli's standard-table mode (jpegli_use_standard_quant_tables, what cjpegli --std_quant sets): a YCbCr frame takes the T.81 Annex K luminance and chrominance tables (LUMINANCE, CHROMINANCE)",
    )
    trellis: Literal["none", "trellis", "adaptive"] | None = Field(
        default=None,
        description="Selects how quantized coefficients are chosen (RdOptimization): plain nearest rounding (the default — output bytes unchanged), per-block AC trellis, or trellis with per-block adaptive λ.",
    )
    process: (
        Literal["baseline", "optimized", "progressive-libjpeg", "progressive-mozjpeg"]
        | None
    ) = Field(
        default=None,
        description="Selects the coding Process: baseline with the typical tables (the default), baseline with tables fitted to the image (Process::Optimized), or progressive with a ProgressiveScript (Process::Progressive).",
    )
    subsampling: Literal["420", "422", "440", "444"] | None = Field(
        default=None,
        description="Sets the chroma ChromaSubsampling used for colour (Rgb8) input. No effect on grayscale. In JpegColorMode::Xyb it subsamples the B channel alone (Self::with_color_mode).",
    )
    color: Literal["ycbcr", "xyb"] | None = Field(
        default=None,
        description="Selects the colour space colour (Rgb8) input is coded in (JpegColorMode). The default JpegColorMode::Ycbcr is the frozen JFIF path.",
    )


class GamutJpegLosslessEncode(_Settings):
    codec: Literal["gamut-jpeg-lossless-encode"] = "gamut-jpeg-lossless-encode"
    predictor: Literal["1", "2", "3", "4", "5", "6", "7"] | None = Field(
        default=None,
        description="Selects the Predictor (Ss) every sample past the first line and column is coded against.",
    )


class GamutJpegDecode(_Settings):
    codec: Literal["gamut-jpeg-decode"] = "gamut-jpeg-decode"


class ImageJpegEncode(_Settings):
    codec: Literal["image-jpeg-encode"] = "image-jpeg-encode"
    quality: int | None = Field(
        default=None,
        ge=1,
        le=100,
        description="Create a new encoder that writes its output to w, and has the quality parameter quality with a value in the range 1-100 where 1 is the worst and 100 is the best.",
    )


class JpegDecoderDecode(_Settings):
    codec: Literal["jpeg-decoder-decode"] = "jpeg-decoder-decode"


class JpegEncoderEncode(_Settings):
    codec: Literal["jpeg-encoder-encode"] = "jpeg-encoder-encode"
    quality: int | None = Field(
        default=None,
        ge=1,
        le=100,
        description="Create a new encoder with the given quality The quality must be between 1 and 100 where 100 is the highest image quality.<br> By default, quality settings below 90 use a chroma subsampling (2x2 / 4:2:0)",
    )
    progressive: bool | None = Field(
        default=None,
        description="Controls if progressive encoding is used. By default, progressive encoding uses 4 scans.<br> Use [set_progressive_scans](Encoder::set_progressive_scans) to use a different number of scans",
    )
    progressive_scans: int | None = Field(
        default=None,
        ge=2,
        le=64,
        description="Set number of scans per component for progressive encoding Number of scans must be between 2 and 64. There is at least one scan for the DC coefficients and one for the remaining 63 AC coefficients.",
    )
    optimize_coding: bool | None = Field(
        default=None,
        description="Set if optimized huffman table should be created Optimized tables result in slightly smaller file sizes but decrease encoding performance.",
    )
    subsampling: Literal["420", "422", "440", "444"] | None = Field(
        default=None, description="Set chroma subsampling factor"
    )
    subsampling_method: Literal["nearest", "average"] | None = Field(
        default=None, description="Set the chroma subsampling method"
    )
    quant_table: (
        Literal[
            "default",
            "flat",
            "ms-ssim",
            "psnr-hvs",
            "imagemagick",
            "klein",
            "dental",
            "visual-detection",
            "improved-detection",
        ]
        | None
    ) = Field(
        default=None,
        description="Set quantization tables for luma and chroma components",
    )


class JpegliDecode(_Settings):
    codec: Literal["jpegli-decode"] = "jpegli-decode"


class JpegliEncode(_Settings):
    codec: Literal["jpegli-encode"] = "jpegli-encode"
    quality: int | None = Field(default=None, ge=1, le=100)
    distance: float | None = Field(default=None, ge=0, le=25)
    quality_control: Literal["quality", "distance"] | None = Field(default=None)
    progressive_level: int | None = Field(default=None, ge=0, le=2)
    optimize_coding: bool | None = Field(default=None)
    adaptive_quantization: bool | None = Field(default=None)
    standard_tables: bool | None = Field(default=None)
    smoothing_factor: int | None = Field(default=None, ge=0, le=100)
    subsampling: Literal["420", "422", "440", "444"] | None = Field(default=None)
    color: Literal["ycbcr", "xyb"] | None = Field(default=None)


class LibjpegTurboDecode(_Settings):
    codec: Literal["libjpeg-turbo-decode"] = "libjpeg-turbo-decode"


class LibjpegTurboEncode(_Settings):
    codec: Literal["libjpeg-turbo-encode"] = "libjpeg-turbo-encode"
    quality: int | None = Field(default=None, ge=1, le=100)
    progressive: bool | None = Field(default=None)
    subsampling: Literal["420", "422", "440", "444"] | None = Field(default=None)
    optimize_coding: bool | None = Field(
        default=None, description="TRUE=optimize entropy encoding parms"
    )
    dct_method: Literal["islow", "ifast", "float"] | None = Field(
        default=None, description="DCT algorithm selector"
    )
    smoothing_factor: int | None = Field(
        default=None, ge=0, le=100, description="1..100, or 0 for no input smoothing"
    )
    lossless_predictor: int | None = Field(default=None, ge=1, le=7)


class MozjpegDecode(_Settings):
    codec: Literal["mozjpeg-decode"] = "mozjpeg-decode"


class MozjpegEncode(_Settings):
    codec: Literal["mozjpeg-encode"] = "mozjpeg-encode"
    quality: int | None = Field(default=None, ge=1, le=100)
    progressive: bool | None = Field(default=None)
    subsampling: Literal["420", "422", "440", "444"] | None = Field(default=None)
    optimize_coding: bool | None = Field(
        default=None, description="TRUE=optimize entropy encoding parms"
    )
    dct_method: Literal["islow", "ifast", "float"] | None = Field(
        default=None, description="DCT algorithm selector"
    )
    smoothing_factor: int | None = Field(
        default=None, ge=0, le=100, description="1..100, or 0 for no input smoothing"
    )
    compress_profile: Literal["max-compression", "fastest"] | None = Field(
        default=None, description="compression profile"
    )
    optimize_scans: bool | None = Field(
        default=None, description="TRUE=optimize progressive coding scans"
    )
    trellis_quant: bool | None = Field(
        default=None, description="TRUE=use trellis quantization"
    )
    trellis_quant_dc: bool | None = Field(
        default=None, description="TRUE=use trellis quant for DC coefficient"
    )
    trellis_eob_opt: bool | None = Field(
        default=None, description="TRUE=optimize for sequences of EOB"
    )
    use_lambda_weight_tbl: bool | None = Field(
        default=None, description="TRUE=use lambda weighting table"
    )
    use_scans_in_trellis: bool | None = Field(
        default=None, description="TRUE=use scans in trellis optimization"
    )
    trellis_q_opt: bool | None = Field(
        default=None, description="TRUE=optimize quant table in trellis loop"
    )
    overshoot_deringing: bool | None = Field(
        default=None,
        description="TRUE=preprocess input to reduce ringing of edges on white background",
    )
    base_quant_tbl_idx: int | None = Field(
        default=None, ge=0, le=8, description="base quantization table index"
    )
    dc_scan_opt_mode: int | None = Field(
        default=None, ge=0, le=2, description="DC scan optimization mode"
    )
    trellis_freq_split: int | None = Field(
        default=None,
        ge=0,
        le=63,
        description="splitting point for frequency in trellis quantization",
    )
    trellis_num_loops: int | None = Field(
        default=None, ge=1, le=50, description="number of trellis loops"
    )
    lambda_log_scale1: float | None = Field(default=None, ge=0, le=30)
    lambda_log_scale2: float | None = Field(default=None, ge=0, le=30)
    trellis_delta_dc_weight: float | None = Field(default=None, ge=0, le=1)


class ZenjpegEncode(_Settings):
    codec: Literal["zenjpeg-encode"] = "zenjpeg-encode"
    quality: float | None = Field(
        default=None,
        ge=0,
        le=100,
        description="Create a YCbCr encoder configuration. YCbCr is the standard JPEG color space, compatible with all decoders. # Arguments - quality: Quality level (0-100 for jpegli scale, or use Quality::* variants)",
    )
    color: Literal["ycbcr", "rgb", "xyb", "xyb-b-quarter"] | None = Field(
        default=None,
        description="Create a YCbCr encoder configuration. YCbCr is the standard JPEG color space, compatible with all decoders. # Arguments - quality: Quality level (0-100 for jpegli scale, or use Quality::* variants)",
    )
    subsampling: Literal["420", "422", "440", "444"] | None = Field(
        default=None,
        description="Create a YCbCr encoder configuration. YCbCr is the standard JPEG color space, compatible with all decoders. # Arguments - quality: Quality level (0-100 for jpegli scale, or use Quality::* variants)",
    )
    optimization: (
        Literal[
            "zen-baseline",
            "zen-progressive",
            "jpegli-baseline",
            "jpegli-progressive",
            "mozjpeg-baseline",
            "mozjpeg-progressive",
            "mozjpeg-max",
            "hybrid-baseline",
            "hybrid-progressive",
            "hybrid-max",
        ]
        | None
    ) = Field(default=None)
    scans: (
        Literal[
            "baseline",
            "progressive",
            "progressive-mozjpeg",
            "progressive-search",
            "smallest",
            "smallest-search",
        ]
        | None
    ) = Field(
        default=None,
        description="Set the scan mode (baseline vs progressive, with script strategy). This is the preferred way to configure progressive encoding.",
    )
    huffman: Literal["optimize", "fixed", "fixed-annex-k"] | None = Field(
        default=None,
        description="Set the Huffman table strategy. Accepts bool, HuffmanStrategy, or HuffmanTableSet. - true → HuffmanStrategy::Optimize (two-pass, smallest files) - false → HuffmanStrategy::Fixed (single-pass, ~2.5% larger)",
    )
    quant_source: Literal["jpegli", "mozjpeg"] | None = Field(
        default=None,
        description="Set the quantization table source. Convenience method. Prefer quant_table_config() for full control — it bundles table source, chroma layout, and custom tables into one type-safe enum.",
    )
    separate_chroma_tables: bool | None = Field(
        default=None,
        description="Use separate quantization tables for Cb and Cr components. When enabled (default), uses 3 quantization tables: - Table 0: Y (luma) - Table 1: Cb (blue chroma) - Table 2: Cr (red chroma)",
    )
    auto_optimize: bool | None = Field(
        default=None,
        description="Enable automatic optimization for best quality/size tradeoff. When enabled, applies hybrid trellis quantization (AQ + rate-distortion optimization) that beats both jpegli and mozjpeg across most quality levels.",
    )
    adaptive_quantization: bool | None = Field(
        default=None,
        description="Enable or disable adaptive quantization (jpegli AQ). When enabled (default), the encoder computes per-block AQ strengths from luminance data, adjusting quantization to allocate more bits to smooth areas and fewer to textured areas.",
    )
    allow_16bit_quant_tables: bool | None = Field(
        default=None,
        description="Allow 16-bit quantization tables. When enabled, quantization values can exceed 255, using 16-bit DQT markers and SOF1 (extended sequential) when needed.",
    )
    deringing: bool | None = Field(
        default=None,
        description='Enable or disable overshoot deringing (enabled by default). Deringing reduces ringing artifacts on white backgrounds by smoothing hard edges. It allows pixel values to "overshoot" beyond the displayable range.',
    )
    downsampling: Literal["box", "gamma-aware", "sharp"] | None = Field(
        default=None,
        description="Set the chroma downsampling method. Only affects RGB/RGBX input with chroma subsampling enabled. Ignored for grayscale, YCbCr input, or 4:4:4 subsampling.",
    )
    pre_blur: float | None = Field(
        default=None,
        ge=0,
        le=10,
        description="Set Gaussian blur sigma applied before encoding (0.0 = disabled). A mild blur (σ ≈ 0.4) before JPEG encoding reduces file size ~5% with negligible perceptual quality loss (butteraugli delta < 0.2).",
    )


class ZenjpegDecode(_Settings):
    codec: Literal["zenjpeg-decode"] = "zenjpeg-decode"


class ZuneJpegDecode(_Settings):
    codec: Literal["zune-jpeg-decode"] = "zune-jpeg-decode"


class GamutPngEncode(_Settings):
    codec: Literal["gamut-png-encode"] = "gamut-png-encode"
    effort: int | None = Field(
        default=None,
        ge=0,
        le=3,
        description="Sets all five size/time knobs at once from a Effort rung — the composed effort dial (issue #484).",
    )
    level: Literal["store", "fast", "default", "best"] | None = Field(
        default=None,
        description="Sets the DEFLATE compression Level used for the image data. Level::Best is the space-efficient (slow) setting.",
    )
    deflate_passes: int | None = Field(
        default=None,
        ge=0,
        le=255,
        description="Sets the Level::Best refinement budget: the maximum number of optimal-parse refinement passes (see DeflateEncoder::with_deflate_passes)",
    )
    optimal_parse_limit: int | None = Field(
        default=None,
        ge=1,
        le=1073741824,
        description="Sets the Level::Best optimal-parse limit: the largest span the shortest-path parse handles in one piece (see DeflateEncoder::with_optimal_parse_limit), defaulting to DeflateEncoder::DEFAULT_OPTIMAL_PARSE_LIMIT (1 MiB).",
    )
    filter: (
        Literal[
            "none",
            "sub",
            "up",
            "average",
            "paeth",
            "min-sum-abs",
            "min-entropy",
            "min-bigrams",
            "min-trial-deflate",
            "brute-force",
        ]
        | None
    ) = Field(default=None, description="Sets the scanline FilterStrategy.")
    auto_reduce: bool | None = Field(
        default=None,
        description="Enables automatic lossless reduction of any EncodeImage input to a smaller encoding when it does not change any pixel: greyscale (at the smallest exactly-representable bit depth), palette, alpha-channel drop, and 16→8 demotion when every …",
    )


class GamutPngDecode(_Settings):
    codec: Literal["gamut-png-decode"] = "gamut-png-decode"


class ImagePngDecode(_Settings):
    codec: Literal["image-png-decode"] = "image-png-decode"


class ImagePngEncode(_Settings):
    codec: Literal["image-png-encode"] = "image-png-encode"
    compression: Literal["uncompressed", "fast", "default", "best"] | None = Field(
        default=None,
        description="DEFLATE compression level of a PNG encoder. The default setting is Fast.",
    )
    level: int | None = Field(
        default=None,
        ge=1,
        le=9,
        description="DEFLATE compression level of a PNG encoder. The default setting is Fast.",
    )
    filter: Literal["none", "sub", "up", "average", "paeth", "adaptive"] | None = Field(
        default=None,
        description="Filter algorithms used to process image data to improve compression. The default filter is Adaptive.",
    )


class LibpngDecode(_Settings):
    codec: Literal["libpng-decode"] = "libpng-decode"


class LibpngEncode(_Settings):
    codec: Literal["libpng-encode"] = "libpng-encode"
    compression: int | None = Field(default=None, ge=0, le=9)
    strategy: Literal["default", "filtered", "huffman", "rle", "fixed"] | None = Field(
        default=None
    )
    memory_level: int | None = Field(default=None, ge=1, le=9)
    window_bits: int | None = Field(
        default=None,
        ge=8,
        le=15,
        description="If PNG_WRITE_OPTIMIZE_CMF_SUPPORTED is defined, libpng will use a smaller value of window_bits if it can do so safely.",
    )
    filter: Literal["none", "sub", "up", "avg", "paeth", "fast", "all"] | None = Field(
        default=None,
        description="Allow the application to select one or more row filters to use.",
    )


class OxipngEncode(_Settings):
    codec: Literal["oxipng-encode"] = "oxipng-encode"
    level: int | None = Field(default=None, ge=0, le=6)
    compression: int | None = Field(
        default=None,
        ge=0,
        le=12,
        description="Which DEFLATE (zlib) algorithm to use Default: Libdeflater",
    )
    zopfli: int | None = Field(
        default=None,
        ge=1,
        le=1000,
        description="Which DEFLATE (zlib) algorithm to use Default: Libdeflater",
    )
    filter: (
        Literal[
            "none",
            "sub",
            "up",
            "average",
            "paeth",
            "min-sum",
            "entropy",
            "bigrams",
            "big-ent",
        ]
        | None
    ) = Field(
        default=None,
        description="Which FilterStrategy to try on the file Default: None,Sub,Entropy,Bigrams",
    )
    fast_evaluation: bool | None = Field(
        default=None,
        description="Whether to use fast evaluation to pick the best filter Default: true",
    )
    interlace: bool | None = Field(
        default=None,
        description="Whether to change the interlacing of the file. - None will not change the current interlacing. - Some(x) will turn interlacing on or off. Default: Some(false)",
    )


class SpngDecode(_Settings):
    codec: Literal["spng-decode"] = "spng-decode"


class SpngEncode(_Settings):
    codec: Literal["spng-encode"] = "spng-encode"
    compression: int | None = Field(default=None, ge=0, le=9)
    window_bits: int | None = Field(default=None, ge=9, le=15)
    memory_level: int | None = Field(default=None, ge=1, le=9)
    strategy: Literal["default", "filtered", "huffman", "rle", "fixed"] | None = Field(
        default=None
    )
    filter: Literal["disabled", "none", "sub", "up", "avg", "paeth", "all"] | None = (
        Field(default=None)
    )


class ZenpngEncode(_Settings):
    codec: Literal["zenpng-encode"] = "zenpng-encode"
    effort: int | None = Field(
        default=None,
        ge=0,
        le=200,
        description="Set compression level. PNG compression level.",
    )
    near_lossless_bits: int | None = Field(
        default=None,
        ge=0,
        le=4,
        description="Set near-lossless bit rounding (0-4). Near-lossless: number of least-significant bits to round (0-4). When set to N > 0, each 8-bit sample has its lowest N bits rounded to the nearest multiple of 2^N.",
    )


class ZenpngDecode(_Settings):
    codec: Literal["zenpng-decode"] = "zenpng-decode"


class ZunePngDecode(_Settings):
    codec: Literal["zune-png-decode"] = "zune-png-decode"


class ZunePngEncode(_Settings):
    codec: Literal["zune-png-encode"] = "zune-png-encode"
    compression: Literal["none", "fastest", "fast", "balanced", "high"] | None = Field(
        default=None,
        description="Set how hard the PNG encoder compresses, see PngCompression. The default is PngCompression::Balanced.",
    )


class GamutWebpEncode(_Settings):
    codec: Literal["gamut-webp-encode"] = "gamut-webp-encode"
    preset: Literal["default", "picture", "photo", "drawing", "icon", "text"] | None = (
        Field(
            default=None,
            description="Applies a lossy preset the way libwebp's WebPConfigPreset does: selects WebpMode::Lossy and sets sns_strength, filter_strength, filter_sharpness and segments to the preset's values.",
        )
    )
    quality: int | None = Field(
        default=None,
        ge=0,
        le=100,
        description="Quality, 0..=100. Values above 100 behave as 100 (the encoder clamps silently) — a frozen contract.",
    )
    method: int | None = Field(
        default=None,
        ge=0,
        le=6,
        description="Compression effort (libwebp's method, 0..=6): how hard the encoder searches, and therefore how long it takes and how small the result is. Applies to **both** modes. It never changes the decoded pixels of a lossless encode",
    )
    segments: int | None = Field(
        default=None,
        ge=1,
        le=4,
        description="The most segments a frame's macroblocks are split into, 1..=4 (libwebp's segments, cwebp's -segments, default 4); 0 behaves as 1 and values above 4 as 4.",
    )
    sns_strength: int | None = Field(
        default=None,
        ge=0,
        le=100,
        description="Spatial-noise-shaping strength, 0..=100 (libwebp's sns_strength, cwebp's -sns, default 50 as in libwebp); values above 100 behave as 100.",
    )
    filter_strength: int | None = Field(
        default=None,
        ge=0,
        le=100,
        description="Loop-filter (deblocking) strength, 0..=100 (libwebp's filter_strength, cwebp's -f, default 60 as in libwebp); values above 100 behave as 100. 0 turns the loop filter off.",
    )
    filter_sharpness: int | None = Field(
        default=None,
        ge=0,
        le=7,
        description="Loop-filter sharpness, 0..=7 (libwebp's filter_sharpness, cwebp's -sharpness, default 0); values above 7 behave as 7.",
    )
    autofilter: bool | None = Field(
        default=None,
        description="Search each segment's loop-filter level against the source rather than keep the one filter_strength derives (libwebp's autofilter, cwebp's -af, libvips' smart_deblock); default false, as in libwebp.",
    )
    sharp_yuv: bool | None = Field(
        default=None,
        description="How the lossy encoder derives 4:2:0 chroma from RGB. The default ChromaDownsampling::Box averages each 2×2 block",
    )
    target_size: int | None = Field(
        default=None,
        ge=1,
        le=1073741824,
        description="A byte budget for the whole file, or None (the default) to encode once at quality — libwebp's target_size (cwebp's -size, libvips' target_size).",
    )
    target_psnr: float | None = Field(
        default=None,
        ge=1,
        le=99,
        description="A fidelity target, or None (the default) to encode once at quality — libwebp's target_PSNR (cwebp's -psnr).",
    )
    passes: int | None = Field(
        default=None,
        ge=1,
        le=255,
        description="The most encodes a target_size or target_psnr search may run (libwebp's pass, libvips' passes); default 3. 0 behaves as 1, which encodes once at quality. The search may stop sooner (see target_size).",
    )


class GamutWebpLosslessEncode(_Settings):
    codec: Literal["gamut-webp-lossless-encode"] = "gamut-webp-lossless-encode"
    preset: int | None = Field(
        default=None,
        ge=0,
        le=9,
        description="Applies a lossless preset the way libwebp's WebPConfigLosslessPreset does (cwebp -z N): selects WebpMode::Lossless and sets effort and quality to the preset's pair, leaving every other field as it was.",
    )
    quality: int | None = Field(
        default=None,
        ge=0,
        le=100,
        description="Quality, 0..=100. Values above 100 behave as 100 (the encoder clamps silently) — a frozen contract.",
    )
    method: int | None = Field(
        default=None,
        ge=0,
        le=6,
        description="Compression effort (libwebp's method, 0..=6): how hard the encoder searches, and therefore how long it takes and how small the result is. Applies to **both** modes. It never changes the decoded pixels of a lossless encode",
    )
    near_lossless: int | None = Field(
        default=None,
        ge=0,
        le=99,
        description="Near-lossless strength, or None (the default) for off — bit-exact. Applies to WebpMode::Lossless only, and is ignored for WebpMode::Lossy.",
    )


class GamutWebpDecode(_Settings):
    codec: Literal["gamut-webp-decode"] = "gamut-webp-decode"


class ImageWebpDecode(_Settings):
    codec: Literal["image-webp-decode"] = "image-webp-decode"


class ImageWebpEncode(_Settings):
    codec: Literal["image-webp-encode"] = "image-webp-encode"
    quality: int | None = Field(
        default=None,
        ge=0,
        le=100,
        description="A quality value for the lossy encoding that must be between 0 and 100. Defaults to 95.",
    )
    predictor_transform: bool | None = Field(
        default=None, description="Use a predictor transform. Enabled by default."
    )


class LibwebpDecode(_Settings):
    codec: Literal["libwebp-decode"] = "libwebp-decode"


class LibwebpEncode(_Settings):
    codec: Literal["libwebp-encode"] = "libwebp-encode"
    preset: Literal["default", "picture", "photo", "drawing", "icon", "text"] | None = (
        Field(default=None)
    )
    quality: float | None = Field(
        default=None,
        ge=0,
        le=100,
        description="between 0 and 100. For lossy, 0 gives the smallest size and 100 the largest. For lossless, this parameter is the amount of effort put into the compression: 0 is the fastest but gives larger files compared to the slowest, but best, 100.",
    )
    lossless: bool | None = Field(
        default=None, description="Lossless encoding (0=lossy(default), 1=lossless)."
    )
    method: int | None = Field(
        default=None,
        ge=0,
        le=6,
        description="quality/speed trade-off (0=fast, 6=slower-better)",
    )
    image_hint: Literal["default", "picture", "photo", "graph"] | None = Field(
        default=None, description="Hint for image type (lossless only for now)."
    )
    target_size: int | None = Field(
        default=None,
        ge=0,
        le=1073741824,
        description="if non-zero, set the desired target size in bytes. Takes precedence over the 'compression' parameter.",
    )
    target_psnr: float | None = Field(
        default=None,
        ge=0,
        le=99,
        description="if non-zero, specifies the minimal distortion to try to achieve. Takes precedence over target_size.",
    )
    segments: int | None = Field(
        default=None,
        ge=1,
        le=4,
        description="maximum number of segments to use, in [1..4]",
    )
    sns_strength: int | None = Field(
        default=None,
        ge=0,
        le=100,
        description="Spatial Noise Shaping. 0=off, 100=maximum.",
    )
    filter_strength: int | None = Field(
        default=None, ge=0, le=100, description="range: [0 = off .. 100 = strongest]"
    )
    filter_sharpness: int | None = Field(
        default=None, ge=0, le=7, description="range: [0 = off .. 7 = least sharp]"
    )
    filter_type: int | None = Field(
        default=None,
        ge=0,
        le=1,
        description="filtering type: 0 = simple, 1 = strong (only used if filter_strength > 0 or autofilter > 0)",
    )
    autofilter: bool | None = Field(
        default=None, description="Auto adjust filter's strength [0 = off, 1 = on]"
    )
    passes: int | None = Field(
        default=None,
        ge=1,
        le=10,
        description="number of entropy-analysis passes (in [1..10]).",
    )
    preprocessing: int | None = Field(
        default=None,
        ge=0,
        le=7,
        description="preprocessing filter: 0=none, 1=segment-smooth, 2=pseudo-random dithering",
    )
    partitions: int | None = Field(
        default=None,
        ge=0,
        le=3,
        description="log2(number of token partitions) in [0..3]. Default is set to 0 for easier progressive decoding.",
    )
    partition_limit: int | None = Field(
        default=None,
        ge=0,
        le=100,
        description="quality degradation allowed to fit the 512k limit on prediction modes coding (0: no degradation, 100: maximum possible degradation).",
    )
    low_memory: bool | None = Field(
        default=None, description="If set, reduce memory usage (but increase CPU use)."
    )
    near_lossless: int | None = Field(
        default=None,
        ge=0,
        le=100,
        description="Near lossless encoding [0 = max loss .. 100 = off (default)].",
    )
    sharp_yuv: bool | None = Field(
        default=None, description="if needed, use sharp (and slow) RGB->YUV conversion"
    )
    qmin: int | None = Field(
        default=None, ge=0, le=100, description="minimum permissible quality factor"
    )
    qmax: int | None = Field(
        default=None, ge=0, le=100, description="maximum permissible quality factor"
    )


class ZenwebpEncode(_Settings):
    codec: Literal["zenwebp-encode"] = "zenwebp-encode"
    preset: (
        Literal["default", "picture", "photo", "drawing", "icon", "text", "auto"] | None
    ) = Field(
        default=None,
        description="Apply a content-aware preset (overrides SNS, filter, sharpness defaults).",
    )
    quality: float | None = Field(
        default=None,
        ge=0,
        le=100,
        description="Set encoding quality (0.0 = smallest file, 100.0 = best quality). Encoding quality (0.0 = smallest, 100.0 = best). Default: 75.0.",
    )
    method: int | None = Field(
        default=None,
        ge=0,
        le=6,
        description="Set method (0 = fastest, 6 = slowest but best compression). Quality/speed tradeoff (0 = fast, 6 = slower but better). Default: 4.",
    )
    segments: int | None = Field(
        default=None,
        ge=1,
        le=4,
        description="Override number of segments for adaptive quantization (1-4). Number of segments (1-4). None = use preset default.",
    )
    sns_strength: int | None = Field(
        default=None,
        ge=0,
        le=100,
        description="Override spatial noise shaping strength (0-100). Higher values preserve more texture detail. Spatial noise shaping strength (0-100). None = use preset default.",
    )
    filter_strength: int | None = Field(
        default=None,
        ge=0,
        le=100,
        description="Override loop filter strength (0-100). Higher values produce smoother output. Loop filter strength (0-100). None = use preset default.",
    )
    filter_sharpness: int | None = Field(
        default=None,
        ge=0,
        le=7,
        description="Override loop filter sharpness (0-7). Loop filter sharpness (0-7). None = use preset default.",
    )
    target_size: int | None = Field(
        default=None,
        ge=1,
        le=1073741824,
        description="Target output file size in bytes (encoder will adjust quality). Target file size in bytes (0 = disabled). Default: 0.",
    )
    target_psnr: float | None = Field(
        default=None,
        ge=1,
        le=99,
        description="Target PSNR in dB (encoder will adjust quality). Target PSNR in dB (0.0 = disabled). Default: 0.0.",
    )
    target_zensim: float | None = Field(
        default=None,
        ge=0,
        le=100,
        description="Target a perceptual zensim score (closed-loop adaptive encode). Accepts either a bare f32 (uses ZensimTarget::new defaults — overshoot=1.5, undershoot=None, max_passes=2)",
    )


class ZenwebpLosslessEncode(_Settings):
    codec: Literal["zenwebp-lossless-encode"] = "zenwebp-lossless-encode"
    quality: float | None = Field(
        default=None,
        ge=0,
        le=100,
        description="Set encoding effort (0.0 = fastest, 100.0 = best compression). Encoding effort (0.0 = fastest, 100.0 = best compression). Default: 75.0.",
    )
    method: int | None = Field(
        default=None,
        ge=0,
        le=6,
        description="Set method (0 = fastest, 6 = slowest but best compression). Quality/speed tradeoff (0 = fast, 6 = slower but better). Default: 4.",
    )
    near_lossless: int | None = Field(
        default=None,
        ge=0,
        le=100,
        description="Enable near-lossless preprocessing (0 = max preprocessing, 100 = off). Values < 100 allow slight color changes to improve compression while maintaining the illusion of lossless quality.",
    )


class ZenwebpDecode(_Settings):
    codec: Literal["zenwebp-decode"] = "zenwebp-decode"


class Dav1dDecode(_Settings):
    codec: Literal["dav1d-decode"] = "dav1d-decode"
    planes: bool | None = Field(default=None)


class GamutAvifEncode(_Settings):
    codec: Literal["gamut-avif-encode"] = "gamut-avif-encode"
    lossless: bool | None = Field(
        default=None,
        description="Creates an encoder that produces a **lossless** still image — the decoded output is bit-exact to the input. This is the default mode, so AvifEncoder::new and AvifEncoder::default return the same encoder",
    )
    quality: int | None = Field(
        default=None,
        ge=0,
        le=100,
        description="Creates an encoder that produces a **lossy** still image at the given quality (0..=100, higher = larger output, closer to the source; values above 100 are clamped).",
    )
    effort: int | None = Field(
        default=None,
        ge=0,
        le=3,
        description="Selects how much mode-decision search the AV1 encode runs: a Effort preset trading search for encode time, applied to **every** AV1 still of the file — the colour item and the alpha auxiliary alike.",
    )
    chroma: Literal["420", "422", "444"] | None = Field(
        default=None,
        description="Selects how chroma is sampled relative to luma — the geometry half of the space/quality tradeoff, and the half that decides which decoders can read the result. AvifMode::Lossy defaults to ChromaSubsampling::Cs420 (AV1 Main profile).",
    )
    matrix: Literal["identity", "bt709", "bt601", "ycgco"] | None = Field(
        default=None,
        description="Selects the CICP matrix the samples are coded through — the colour half of the space/quality tradeoff.",
    )
    range: Literal["limited", "full"] | None = Field(
        default=None,
        description="Selects the signal range the coded samples occupy, signalled in colr and the AV1 sequence header. Defaults to ColorRange::Full, the AVIF ecosystem's default. Ignored by AvifMode::Lossless, by an identity-matrix encode and by a Gray8 one.",
    )
    depth: Literal["8", "10", "12"] | None = Field(
        default=None,
        description="Selects the depth the samples are coded at: BitDepth::Ten or BitDepth::Twelve for any input, or BitDepth::Eight for an 8-bit one.",
    )
    auto_tiling: bool | None = Field(
        default=None,
        description="Lets the encoder pick each still's tile layout from its size, as libavif's autoTiling does, in place of with_tiling's. Off by default.",
    )
    tile_cols_log2: int | None = Field(
        default=None,
        ge=0,
        le=6,
        description="Selects the tile layout every AV1 still of the file is coded in — colour and alpha alike — as a gamut-av1 Tiling request, which the encoder clamps per frame to what AV1 §5.9.15 and the frame's level allow.",
    )
    tile_rows_log2: int | None = Field(
        default=None,
        ge=0,
        le=6,
        description="Selects the tile layout every AV1 still of the file is coded in — colour and alpha alike — as a gamut-av1 Tiling request, which the encoder clamps per frame to what AV1 §5.9.15 and the frame's level allow.",
    )


class GamutAvifDecode(_Settings):
    codec: Literal["gamut-avif-decode"] = "gamut-avif-decode"
    planes: bool | None = Field(default=None)


class LibavifDecode(_Settings):
    codec: Literal["libavif-decode"] = "libavif-decode"
    planes: bool | None = Field(default=None)


class LibavifEncode(_Settings):
    codec: Literal["libavif-encode"] = "libavif-encode"
    quality: int | None = Field(
        default=None,
        ge=0,
        le=100,
        description="Encode quality for the YUV image, in [AVIF_QUALITY_WORST - AVIF_QUALITY_BEST].",
    )
    speed: int | None = Field(
        default=None,
        ge=0,
        le=10,
        description='Speed range: [AVIF_SPEED_SLOWEST - AVIF_SPEED_FASTEST]. Slower should make for a better quality image in fewer bytes. AVIF_SPEED_DEFAULT means "Leave the AV1 codec to its default speed settings".',
    )
    tile_rows_log2: int | None = Field(
        default=None,
        ge=0,
        le=6,
        description="Tiling splits the image into a grid of smaller images (tiles), allowing parallelization of encoding/decoding and/or incremental decoding. Tiling also allows encoding larger images.",
    )
    tile_cols_log2: int | None = Field(default=None, ge=0, le=6)
    auto_tiling: bool | None = Field(
        default=None,
        description="If autoTiling is set to AVIF_TRUE, libavif ignores tileRowsLog2 and tileColsLog2 and automatically chooses suitable tiling values.",
    )
    yuv: Literal["420", "422", "444"] | None = Field(default=None)
    depth: Literal["8", "10", "12"] | None = Field(
        default=None,
        description="all planes must share this depth; if depth>8, all planes are uint16_t internally",
    )
    matrix: Literal["bt601", "bt709", "identity"] | None = Field(default=None)
    tune: Literal["iq", "ssim", "ssimulacra2", "psnr"] | None = Field(
        default=None,
        description="\\brief Codec control function to set visual tuning, aom_tune_metric (int) parameter The default is AOM_TUNE_PSNR. 24",
    )
    tune_content: Literal["default", "screen", "film"] | None = Field(
        default=None,
        description="\\brief Codec control function to set content type, aom_tune_content parameter - AOM_CONTENT_DEFAULT = Regular video content (default) - AOM_CONTENT_SCREEN = Screen capture content - AOM_CONTENT_FILM = Film content",
    )
    sharpness: int | None = Field(
        default=None,
        ge=0,
        le=7,
        description="\\brief Codec control function to set the sharpness parameter, unsigned int parameter. This parameter controls the level at which rate-distortion optimization of transform coefficients favors sharpness in the block. Valid range: 0..7.",
    )
    enable_adaptive_sharpness: bool | None = Field(
        default=None,
        description="\\brief Codec control to enable adaptive sharpness, which modulates sharpness based on frame QP, unsigned int parameter. Adaptive sharpness helps mitigate blocking artifacts in the low to medium quality range. - 0 = disable (default)",
    )
    aq_mode: int | None = Field(
        default=None,
        ge=0,
        le=3,
        description="\\brief Codec control function to set adaptive quantization mode, unsigned int parameter AV1 has a segment based feature that allows encoder to adaptively change quantization parameter for each segment within a frame to improve the …",
    )
    deltaq_mode: int | None = Field(
        default=None,
        ge=0,
        le=6,
        description="\\brief Codec control function to set the delta q mode, unsigned int parameter AV1 supports a delta q mode feature, that allows modulating q per superblock.",
    )
    deltaq_strength: int | None = Field(
        default=None,
        ge=0,
        le=1000,
        description="\\brief Set --deltaq-mode strength, where the value is a percentage, unsigned int parameter. Valid range: [0, 1000]",
    )
    enable_chroma_deltaq: bool | None = Field(
        default=None,
        description="\\brief Codec control function to turn on / off delta quantization in chroma planes for a sequence, int parameter - 0 = disable (default) - 1 = enable",
    )
    enable_qm: bool | None = Field(
        default=None,
        description="\\brief Codec control function to encode with quantisation matrices, unsigned int parameter AOM can operate with default quantisation matrices dependent on quantisation level and block type. - 0 = disable (default) - 1 = enable",
    )
    qm_min: int | None = Field(
        default=None,
        ge=0,
        le=15,
        description="\\brief Codec control function to set the min quant matrix flatness, unsigned int parameter AOM can operate with different ranges of quantisation matrices. As quantisation levels increase, the matrices get flatter.",
    )
    qm_max: int | None = Field(
        default=None,
        ge=0,
        le=15,
        description="\\brief Codec control function to set the max quant matrix flatness, unsigned int parameter AOM can operate with different ranges of quantisation matrices. As quantisation levels increase, the matrices get flatter.",
    )
    quant_b_adapt: int | None = Field(
        default=None,
        ge=0,
        le=1,
        description="\\brief Control to use adaptive quantize_b, int parameter",
    )
    disable_trellis_quant: int | None = Field(
        default=None,
        ge=0,
        le=3,
        description="\\brief Codec control function to encode without trellis quantization, unsigned int parameter - 0 = apply trellis quantization (default)",
    )
    enable_cdef: int | None = Field(
        default=None,
        ge=0,
        le=3,
        description="\\brief Codec control function to encode with CDEF, unsigned int parameter CDEF is the constrained directional enhancement filter which is an in-loop filter aiming to remove coding artifacts - 0 = disable - 1 = enable for all frames …",
    )
    enable_restoration: bool | None = Field(
        default=None,
        description="\\brief Codec control function to encode with Loop Restoration Filter, unsigned int parameter - 0 = disable - 1 = enable (default) \\note Excluded from CONFIG_REALTIME_ONLY build.",
    )
    loopfilter_control: int | None = Field(
        default=None,
        ge=0,
        le=3,
        description="\\brief Codec control to control loop filter - 0 = Loop filter is disabled for all frames - 1 = Loop filter is enabled for all frames - 2 = Loop filter is disabled for non-reference frames - 3 = Loop filter is disabled for the frames with …",
    )
    enable_tx64: bool | None = Field(
        default=None,
        description="\\brief Codec control function to turn on / off 64-length transforms, int parameter This will enable or disable usage of length 64 transforms in any direction. - 0 = disable - 1 = enable (default)",
    )
    sb_size: Literal["dynamic", "64", "128"] | None = Field(
        default=None,
        description="\\brief Codec control function to set intended superblock size, unsigned int parameter By default, the superblock size is determined separately for each frame by the encoder.",
    )
    denoise_noise_level: int | None = Field(
        default=None,
        ge=0,
        le=50,
        description="\\brief Sets the noise level, int parameter",
    )
    enable_dnl_denoising: bool | None = Field(
        default=None,
        description="\\brief Control to set encoding the denoised frame from denoise-noise-level - 0 = disabled/encode the original frame - 1 = enabled/encode the denoised frame (default)",
    )


class Libgav1Decode(_Settings):
    codec: Literal["libgav1-decode"] = "libgav1-decode"
    planes: bool | None = Field(default=None)


class Rav1dDecode(_Settings):
    codec: Literal["rav1d-decode"] = "rav1d-decode"
    planes: bool | None = Field(default=None)


class Rav1eEncode(_Settings):
    codec: Literal["rav1e-encode"] = "rav1e-encode"
    quality: int | None = Field(
        default=None, ge=0, le=100, description="The base quantizer to use."
    )
    speed: int | None = Field(
        default=None,
        ge=0,
        le=10,
        description="Settings which affect the encoding speed vs. quality trade-off.",
    )
    tune: Literal["psnr", "psychovisual"] | None = Field(
        default=None, description="Metric to tune the quality for."
    )
    chroma: Literal["420", "444"] | None = Field(
        default=None, description="Chroma subsampling."
    )
    depth: Literal["8", "10"] | None = Field(
        default=None,
        description="data format and ancillary color information Bit depth.",
    )
    still_picture: bool | None = Field(
        default=None, description="Still picture mode flag."
    )
    low_latency: bool | None = Field(
        default=None,
        description="Flag to enable low latency mode. In this mode the frame reordering is disabled.",
    )
    tiles: int | None = Field(
        default=None,
        ge=1,
        le=4096,
        description="Total number of tiles desired. Encoder will try to optimally split to reach this number of tiles, rounded up. Overrides tile_cols and tile_rows. tile_cols: #structfield.tile_cols tile_rows: #structfield.tile_rows",
    )


class SvtAv1Encode(_Settings):
    codec: Literal["svt-av1-encode"] = "svt-av1-encode"
    quality: int | None = Field(
        default=None,
        ge=0,
        le=100,
        description="Encode quality for the YUV image, in [AVIF_QUALITY_WORST - AVIF_QUALITY_BEST].",
    )
    speed: int | None = Field(
        default=None,
        ge=0,
        le=10,
        description='Speed range: [AVIF_SPEED_SLOWEST - AVIF_SPEED_FASTEST]. Slower should make for a better quality image in fewer bytes. AVIF_SPEED_DEFAULT means "Leave the AV1 codec to its default speed settings".',
    )
    tile_rows_log2: int | None = Field(
        default=None,
        ge=0,
        le=6,
        description="Tiling splits the image into a grid of smaller images (tiles), allowing parallelization of encoding/decoding and/or incremental decoding. Tiling also allows encoding larger images.",
    )
    tile_cols_log2: int | None = Field(default=None, ge=0, le=6)
    auto_tiling: bool | None = Field(
        default=None,
        description="If autoTiling is set to AVIF_TRUE, libavif ignores tileRowsLog2 and tileColsLog2 and automatically chooses suitable tiling values.",
    )
    depth: Literal["8", "10"] | None = Field(
        default=None,
        description="all planes must share this depth; if depth>8, all planes are uint16_t internally",
    )
    tune: Literal["vq", "psnr", "ssim", "iq", "ms-ssim"] | None = Field(
        default=None,
        description="@brief Tune for a particular metric; 0: VQ, 1: PSNR, 2: SSIM, 3: IQ (Image Quality), 4: MS-SSIM, 5: VMAF. Default is 1.",
    )
    sharpness: int | None = Field(
        default=None,
        ge=-7,
        le=7,
        description="@brief Bias towards decreased/increased sharpness in the deblocking loop filter & during rate distortion Minimum value is -7 (less sharp). Maximum value is 7 (more sharp). Default is 0 (medium sharpness).",
    )
    aq_mode: int | None = Field(
        default=None,
        ge=0,
        le=2,
        description="Adaptive quantization used within a frame. For rc_mode 0, setting this to: 0: use CQP mode 1: variance-based segmentation 2: CRF (per-frame QPs and per-SB delta-QPs derived using TPL)",
    )
    enable_variance_boost: bool | None = Field(
        default=None,
        description="Variance Boost false = disable Variance Boost true = enable Variance Boost Default is false.",
    )
    variance_boost_strength: int | None = Field(
        default=None,
        ge=1,
        le=4,
        description="@brief Selects the curve strength to boost low variance regions according to a fast-growing formula Default is 2",
    )
    variance_octile: int | None = Field(
        default=None,
        ge=1,
        le=8,
        description="@brief Picks a set of eight 8x8 variance values per superblock to determine boost Lower values enable detecting more blocks that need boosting, at the expense of more possible false positives (overall bitrate increase)",
    )
    variance_boost_curve: int | None = Field(
        default=None,
        ge=0,
        le=2,
        description="@brief Enable the user to configure which curve variance boost uses.",
    )
    enable_qm: bool | None = Field(
        default=None,
        description="@brief Signal to the library to enable quantisation matrices Default is false.",
    )
    qm_min: int | None = Field(
        default=None,
        ge=0,
        le=15,
        description="@brief Min quant matrix flatness. Applicable when enable_qm is true. Min value is 0. Max value is 15. Default is 8.",
    )
    qm_max: int | None = Field(
        default=None,
        ge=0,
        le=15,
        description="@brief Max quant matrix flatness. Applicable when enable_qm is true. Min value is 0. Max value is 15. Default is 15.",
    )
    chroma_qm_min: int | None = Field(
        default=None,
        ge=0,
        le=15,
        description="@brief Min chroma quant matrix flatness. Applicable when enable_qm is true. Min value is 0. Max value is 15. Default is 8.",
    )
    chroma_qm_max: int | None = Field(
        default=None,
        ge=0,
        le=15,
        description="@brief Max chroma quant matrix flatness. Applicable when enable_qm is true. Min value is 0. Max value is 15. Default is 15.",
    )
    luma_y_dc_qindex_offset: int | None = Field(default=None, ge=-64, le=63)
    chroma_u_dc_qindex_offset: int | None = Field(default=None, ge=-64, le=63)
    chroma_u_ac_qindex_offset: int | None = Field(default=None, ge=-64, le=63)
    chroma_v_dc_qindex_offset: int | None = Field(default=None, ge=-64, le=63)
    chroma_v_ac_qindex_offset: int | None = Field(default=None, ge=-64, le=63)
    max_tx_size: Literal["32", "64"] | None = Field(
        default=None,
        description="@brief Limit transform sizes to the specified size 32: use transform sizes up to 32x32 pixels 64: use transform sizes up to 64x64 pixels Default is 64 Note: Setting the max transform size to 32 can be useful under some circumstances (e.g.",
    )
    ac_bias: float | None = Field(
        default=None,
        ge=0,
        le=8,
        description="@brief Strength of the internal RD metric to bias toward high-frequency error (helps with texture preservation and film grain retention) 0.00: disable AC bias 1.00: enable AC bias with a strength of 1.00 Default is 0.00.",
    )
    luminance_qp_bias: int | None = Field(
        default=None,
        ge=0,
        le=100,
        description="@brief Frame-level luminance-based QP bias to improve quality in low luma scenarios Works by adjusting frame-level QP based on average luminance across a frame 0: Disable luminance-based QP bias 1-100: Enable frame-level luminance-based QP …",
    )
    enable_dlf: int | None = Field(
        default=None,
        ge=0,
        le=2,
        description="@brief Deblocking loop filter control 0: disabled 1: enabled 2: more accurate (slower)",
    )
    enable_cdef: int | None = Field(
        default=None, ge=-1, le=10, description="CDEF Level Default is -1."
    )
    enable_restoration: int | None = Field(
        default=None,
        ge=-1,
        le=1,
        description="Restoration filtering enable/disable set Self-Guided (sg) mode set Wiener (wn) mode Default is -1.",
    )
    enable_intrabc: bool | None = Field(
        default=None,
        description="@brief Enable Intra Block Copy false: off true: on (default, preset-based) Default is true.",
    )
    hbd_mds: int | None = Field(
        default=None,
        ge=-1,
        le=2,
        description="@brief High Bit-Depth Mode Decision, used to control the bit-depth of the mode decision path. -1: preset determined (auto) 0: full 8-bit MD 1: full 10-bit MD 2: hybrid 8/10-bit MD Default is -1",
    )
    screen_content_mode: int | None = Field(
        default=None,
        ge=0,
        le=3,
        description="Flag to signal the content being a screen sharing content type Default is 0.",
    )
    fast_decode: int | None = Field(
        default=None,
        ge=0,
        le=2,
        description="Decoder-speed-targeted encoder optimization level (produce bitstreams that can be decoded faster). 0: No decoder-targeted speed optimization 1: Level 1 of decoder-targeted speed optimizations (faster decoder-speed than level 0)",
    )
    film_grain: int | None = Field(
        default=None,
        ge=0,
        le=50,
        description="Film grain denoising the input picture Flag to enable the denoising Default is 0.",
    )
    film_grain_denoise: int | None = Field(
        default=None,
        ge=0,
        le=1,
        description="@brief Determines how much denoising is used. Only applicable when film grain is ON. 0 is no denoising 1 is full denoising Default is 0.",
    )
    adaptive_film_grain: bool | None = Field(
        default=None,
        description="@brief Toggle default film grain blocksize behavior 0: use default blocksize behavior (32x32) 1: use adaptive blocksize based on resolution - 8x8 for <4k - 16x16 for 4k Default is 1",
    )


class ZenavifEncode(_Settings):
    codec: Literal["zenavif-encode"] = "zenavif-encode"
    quality: float | None = Field(
        default=None,
        ge=1,
        le=100,
        description="Set encoding quality (1.0 = worst, 100.0 = best/lossless)",
    )
    speed: int | None = Field(
        default=None,
        ge=1,
        le=10,
        description="Set encoding speed (1 = slowest/best, 10 = fastest/worst)",
    )
    backend: Literal["svt", "ravif"] | None = Field(
        default=None,
        description="Select the AV1 encoder backend explicitly. **Without this call the backend is automatic:** each encode prefers Av1Backend::Zenav1Svt and, before any work starts, falls back to Av1Backend::Zenav1Aom (with zenav1-aom-encode, stills only)",
    )
    lossless: bool | None = Field(
        default=None,
        description="Enable/disable mathematically lossless encoding. Default: disabled. Honoured exactly or refused, never coded lossy: zenav1-svt and zenav1-aom code lossless from RGB identity planes (.color_model(EncodeColorModel::Rgb), 4:4:4)",
    )
    chroma: Literal["420", "444"] | None = Field(
        default=None,
        description="Set chroma subsampling for the encoded color image. Default is EncodeChromaSubsampling::Yuv444 (full-resolution chroma). 4:2:0 trades chroma resolution for ~25–35 % smaller files on photographic content.",
    )
    color: Literal["ycbcr", "rgb"] | None = Field(
        default=None,
        description="Set the internal color model YCbCr (default) produces smaller files. RGB may be better for lossless.",
    )
    bit_depth: Literal["8", "10"] | None = Field(
        default=None, description="Set the output bit depth"
    )
    range: Literal["full", "limited"] | None = Field(
        default=None,
        description="Set pixel value range for AV1 encoding. Default is full range. Use limited/narrow range for broadcast content that already uses studio levels (16–235 for 8-bit, 64–940 for 10-bit).",
    )
    tune: Literal["vq", "psnr", "ssim", "still-image", "ms-ssim"] | None = Field(
        default=None, description="Select the rate-distortion target."
    )
    sharpness: int | None = Field(
        default=None,
        ge=-7,
        le=7,
        description="Loop-filter sharpness, -7..=7 (clamped), as in SVT-AV1's --sharpness. Behaves as a set of discrete switches rather than a smooth dial; negative values favor smoothing.",
    )
    variance_boost: int | None = Field(
        default=None,
        ge=0,
        le=4,
        description="Variance boost (adaptive quantization): lower the quantizer on low-contrast superblocks. None turns it off; Some(strength) turns it on at strength 1..=4 (clamped). Strengths 3 and 4 code the same.",
    )
    variance_octile: int | None = Field(
        default=None,
        ge=1,
        le=8,
        description="How much of a superblock must be low-contrast before variance boost applies, in eighths, 1..=8 (clamped; upstream recommends 4–7).",
    )
    quantization_matrices: bool | None = Field(
        default=None,
        description="Quantization matrices. None turns them off; Some((min, max)) turns them on with levels 0..=15 (clamped, 15 = flat), applied to luma and chroma alike. Levels are ordered so that min <= max.",
    )
    ac_bias: float | None = Field(
        default=None,
        ge=0,
        le=8,
        description="Bias rate-distortion decisions toward retaining high-frequency texture and grain, 0.0..=8.0 (clamped; non-finite values select 0.0).",
    )
    screen_content: bool | None = Field(
        default=None,
        description="Screen-content tools (palette and intra block copy). None lets the speed preset decide; Some(true) forces anti-alias-aware detection on, which is decisive on text and UI; Some(false) turns them off.",
    )
    qm: bool | None = Field(
        default=None,
        description="Enable/disable AV1 quantization matrices (imazen/rav1e fork). QM applies frequency-dependent quantization weights for ~10% BD-rate improvement. Default: enabled.",
    )
    vaq_strength: float | None = Field(
        default=None,
        ge=0,
        le=4,
        description="Enable/disable variance adaptive quantization (imazen/rav1e fork). Allocates more bits to smooth regions, fewer to textured regions. Default: enabled, strength 0.5.",
    )
    still_image_tuning: bool | None = Field(
        default=None,
        description="Enable/disable **zenravif's** still-image tuning (imazen/rav1e fork). Uses perceptual distortion metric with reduced CDEF/deblock for detail preservation.",
    )
    seg_boost: float | None = Field(
        default=None,
        ge=0.5,
        le=4,
        description="Set segmentation boost power. 1.0 = off, >1.0 widens per-segment QP deltas. None = leave at zenravif default (1.0).",
    )
    cdef: bool | None = Field(
        default=None,
        description="Override CDEF on/off (None = use speed preset default).",
    )
    rdo_tx_decision: bool | None = Field(
        default=None,
        description="Override RDO transform-decision search at speed ≥ 6. None (default) follows the speed preset: speed 6+ disables RDO TX decision entirely (intra blocks use DCT-DCT only). Some(true) forces a full per-block TX-type search; Some(false)",
    )
    sgr_full: bool | None = Field(
        default=None,
        description="Override SGR self-guided restoration to Full (16 parameter sets) vs Reduced (8 sets at speed ≥5). None = use speed preset.",
    )
    lru_on_skip: bool | None = Field(
        default=None,
        description="Override searching loop restoration on skip blocks. None = preset.",
    )
    segmentation_complex: bool | None = Field(
        default=None,
        description="Override segmentation Complex (k-means) vs Simple. None = preset.",
    )
    encode_bottomup: bool | None = Field(
        default=None,
        description="Override bottom-up partition search (vs top-down at speed ≥4). None = preset.",
    )
    trellis: bool | None = Field(
        default=None,
        description="Override trellis quantization (Viterbi DP coefficient optimization). None = leave at zenravif default (off).",
    )


class ZenavifDecode(_Settings):
    codec: Literal["zenavif-decode"] = "zenavif-decode"
    planes: bool | None = Field(default=None)


class GamutJxlEncode(_Settings):
    codec: Literal["gamut-jxl-encode"] = "gamut-jxl-encode"
    distance: float | None = Field(
        default=None,
        ge=0,
        le=25,
        description="Creates an encoder that produces a **lossy** stream at the given Butteraugli Distance (1.0 = visually lossless; larger = smaller file, lower quality).",
    )
    effort: int | None = Field(
        default=None,
        ge=1,
        le=10,
        description="Sets the Effort (speed/density trade-off). Returns the updated encoder for chaining.",
    )
    modular: Literal["-1", "0", "1"] | None = Field(
        default=None,
        description="Sets the ModularMode (which coding tool libjxl uses, or ModularMode::Auto to let it choose). Returns the updated encoder for chaining.",
    )
    decoding_speed: Literal["0", "1", "2", "3", "4"] | None = Field(
        default=None,
        description="Sets the decoding-speed tier (DECODING_SPEED). Returns the updated settings.",
    )
    resampling: Literal["1", "2", "4", "8"] | None = Field(
        default=None,
        description="Sets how far the image is downsampled before compression (RESAMPLING, cjxl --resampling). Returns the updated settings. An alpha channel is downsampled with the colour.",
    )
    photon_noise: int | None = Field(
        default=None,
        ge=0,
        le=102400,
        description="Sets photon-noise synthesis at the given ISO-like strength (PHOTON_NOISE, cjxl --photon_noise_iso). Returns the updated settings.",
    )
    noise: Literal["0", "1"] | None = Field(
        default=None,
        description="Sets adaptive noise generation (NOISE): libjxl estimates the image's own noise and has the decoder synthesize it. Returns the updated settings. libjxl recommends with_photon_noise_iso over this one.",
    )
    dots: Literal["0", "1"] | None = Field(
        default=None,
        description="Sets dots generation (DOTS): small bright or dark spots coded apart from the image. Returns the updated settings. libjxl looks for dots only in an image it found no [patches](Self::with_patches)",
    )
    patches: Literal["0", "1"] | None = Field(
        default=None,
        description="Sets patches generation (PATCHES): repeated shapes such as glyphs coded once and reused. Returns the updated settings.",
    )
    epf: Literal["0", "1", "2", "3"] | None = Field(
        default=None,
        description="Sets the strength of the decoder's edge-preserving filter (EPF, cjxl --epf). Returns the updated settings. The filter changes decoded samples, so any level above EdgePreservingFilter::Off on a [lossless](crate::JxlEncoder::lossless)",
    )
    gaborish: Literal["0", "1"] | None = Field(
        default=None,
        description="Sets the gaborish filter (GABORISH, cjxl --gaborish), a mild decoder-side blur the encoder sharpens against. Returns the updated settings. The blur changes decoded samples, so On for a [lossless](crate::JxlEncoder::lossless)",
    )
    group_order: Literal["0", "1"] | None = Field(
        default=None,
        description="Sets the order groups are stored in (GROUP_ORDER, cjxl --group_order). Returns the updated settings. A frame that fits in one group has no order to choose, so the setting changes nothing there.",
    )
    responsive: Literal["0", "1"] | None = Field(
        default=None,
        description="Sets progressive (responsive) Modular encoding (RESPONSIVE). Returns the updated settings.",
    )
    progressive_ac: Literal["0", "1"] | None = Field(
        default=None,
        description="Sets the spectral AC progression (PROGRESSIVE_AC). Returns the updated settings.",
    )
    qprogressive_ac: Literal["0", "1"] | None = Field(
        default=None,
        description="Sets the quantization AC progression (QPROGRESSIVE_AC). Returns the updated settings.",
    )
    progressive_dc: Literal["0", "1", "2"] | None = Field(
        default=None,
        description="Sets the lower-resolution DC passes (PROGRESSIVE_DC). Returns the updated settings.",
    )
    modular_color_space: int | None = Field(
        default=None,
        ge=0,
        le=41,
        description="Sets the reversible colour transform applied to the whole Modular frame, as a JPEG XL RCT index 0..=41: 0 is none and 6 is YCoCg (MODULAR_COLOR_SPACE, cjxl --modular_colorspace). Returns the updated settings.",
    )
    modular_group_size: Literal["0", "1", "2", "3"] | None = Field(
        default=None,
        description="Sets the group size of a Modular frame (MODULAR_GROUP_SIZE, cjxl --modular_group_size). Returns the updated settings.",
    )
    modular_predictor: (
        Literal[
            "0",
            "1",
            "2",
            "3",
            "4",
            "5",
            "6",
            "7",
            "8",
            "9",
            "10",
            "11",
            "12",
            "13",
            "14",
            "15",
        ]
        | None
    ) = Field(
        default=None,
        description="Sets the predictor of Modular coding (MODULAR_PREDICTOR, cjxl --modular_predictor). Returns the updated settings.",
    )
    modular_ma_tree_learning_percent: float | None = Field(
        default=None,
        ge=0,
        le=100,
        description="Sets the share of pixels Modular coding learns its MA (context) trees from, as a percentage 0.0..=100.0 (MODULAR_MA_TREE_LEARNING_PERCENT, cjxl --iterations). Returns the updated settings.",
    )
    modular_nb_prev_channels: int | None = Field(
        default=None,
        ge=0,
        le=11,
        description="Sets how many previous channels Modular coding may use as context, 0..=11 (MODULAR_NB_PREV_CHANNELS, cjxl --modular_nb_prev_channels). Returns the updated settings.",
    )


class GamutJxlPureEncode(_Settings):
    codec: Literal["gamut-jxl-pure-encode"] = "gamut-jxl-pure-encode"


class GamutJxlDecode(_Settings):
    codec: Literal["gamut-jxl-decode"] = "gamut-jxl-decode"


class GamutMeridianEncode(_Settings):
    codec: Literal["gamut-meridian-encode"] = "gamut-meridian-encode"
    distance: float | None = Field(
        default=None,
        ge=0.5,
        le=2,
        description="The Butteraugli distances this encoder codes.",
    )


class JixelEncode(_Settings):
    codec: Literal["jixel-encode"] = "jixel-encode"
    distance: float | None = Field(
        default=None,
        ge=0,
        le=25,
        description="Convenience builder with the given butteraugli distance and otherwise default settings (sRGB primaries, linear transfer). Positive, finite lossy distance, clamped to a minimum of 0.05. Ignored when lossless is true.",
    )
    effort: Literal["1", "2", "3", "4", "5", "6", "7"] | None = Field(
        default=None,
        description="Select the encode-speed/density tradeoff (see Speed). Speed::Slow and Speed::ExtraSlow also turn on EncodeConfig::patches, EncodeConfig::glyph_templates, EncodeConfig::patch_epf, EncodeConfig::vector_layers and EncodeConfig::crop_frames",
    )
    arbiter: Literal["ssimulacra2", "cvvdp"] | None = Field(
        default=None,
        description="Select the metric the lossy encoder tunes for (see Arbiter). Metric the lossy encoder tunes for (see Arbiter). Default Arbiter::Ssimulacra2.",
    )
    decoding_speed: Literal["fastest", "fast", "slow"] | None = Field(
        default=None,
        description="Select the lossless decode-speed/density tradeoff (see DecodingSpeed). Decode-speed/density tradeoff for lossless encoding (see DecodingSpeed). Ignored for lossy.",
    )
    coding_transform: Literal["xyb", "ycbcr", "rgb"] | None = Field(
        default=None,
        description="Code lossy frames in transform (see CodingTransform). Color transform of lossy frames (see CodingTransform).",
    )
    grain: Literal["off", "auto"] | None = Field(
        default=None,
        description="Decoder-side grain synthesis (see EncodeConfig::grain). Decoder-side grain synthesis over lossy VarDCT frames (see Grain). The decoder adds fine high-passed noise scaled per intensity; the frame carries only the 8-point strength table.",
    )
    learned_rate: bool | None = Field(
        default=None,
        description="Price VarDCT transform candidates by the image's own coefficient statistics (see EncodeConfig::learned_rate). Choose VarDCT transforms by what each candidate costs under the image's own coefficient statistics instead of a fixed rate model.",
    )
    lossy_modular: Literal["off", "auto", "force"] | None = Field(
        default=None,
        description="Select the lossy encoding arm (see LossyModular). Lossy encoding arm selection (see LossyModular). Default Off.",
    )
    modular_vertical_first: bool | None = Field(
        default=None,
        description="Start the shared XYB Squeeze pyramid vertically when forcing lossy Modular. See [EncodeConfig::modular_vertical_first]. Start the shared Squeeze pyramid vertically in XYB frames encoded with [LossyModular::Force].",
    )
    near_lossless: int | None = Field(
        default=None,
        ge=0,
        le=255,
        description="Bound the per-channel error of a lossless encode (see EncodeConfig::near_lossless). Near-lossless bound for lossless encodes: the maximum absolute error per channel, in input code values. 0 (default) keeps every sample exact.",
    )
    progressive: bool | None = Field(
        default=None,
        description="Enable progressive lossless. Only effective when lossless. If true (and lossless), use the progressive Squeeze transform: a low-res preview that refines to bit-exact. Works at any size (single- and multi-group) and with alpha.",
    )
    progressive_passes: int | None = Field(
        default=None,
        ge=1,
        le=4,
        description="Number of VarDCT passes for **lossy** progressive encoding. None falls back to progressive (2 passes if set, else 1). Some(1) = single pass; Some(n)",
    )
    progressive_dc: bool | None = Field(
        default=None,
        description="Code the lossy DC as a progressive DC frame (see EncodeConfig::progressive_dc).",
    )
    progressive_dc_levels: int | None = Field(
        default=None,
        ge=1,
        le=16,
        description="Limit the progressive DC frame to its levels finest squeeze levels (see EncodeConfig::progressive_dc_levels). Squeeze levels of the progressive DC frame, finest first; each level halves the preview resolution. None (default)",
    )
    group_order: Literal["scanline", "center-first", "diagonals"] | None = Field(
        default=None,
        description="Store the lossy VarDCT groups in order (see GroupOrder). Codestream order of the lossy VarDCT groups (see GroupOrder). Default GroupOrder::Scanline.",
    )


class JxlOxideDecode(_Settings):
    codec: Literal["jxl-oxide-decode"] = "jxl-oxide-decode"


class JxlRsDecode(_Settings):
    codec: Literal["jxl-rs-decode"] = "jxl-rs-decode"


class LibjxlDecode(_Settings):
    codec: Literal["libjxl-decode"] = "libjxl-decode"


class LibjxlEncode(_Settings):
    codec: Literal["libjxl-encode"] = "libjxl-encode"
    distance: float | None = Field(default=None, ge=0, le=25)
    effort: int | None = Field(
        default=None,
        ge=1,
        le=10,
        description="Sets encoder effort/speed level without affecting decoding speed. Valid values are, from faster to slower speed: 1:lightning 2:thunder 3:falcon 4:cheetah 5:hare 6:wombat 7:squirrel 8:kitten 9:tortoise 10:glacier. Default: squirrel (7).",
    )
    decoding_speed: int | None = Field(
        default=None,
        ge=0,
        le=4,
        description="Sets the decoding speed tier for the provided options. Minimum is 0 (slowest to decode, best quality/density), and maximum is 4 (fastest to decode, at the cost of some quality/density). Default is 0.",
    )
    resampling: int | None = Field(
        default=None,
        ge=-1,
        le=8,
        description="Sets resampling option. If enabled, the image is downsampled before compression, and upsampled to original size in the decoder.",
    )
    photon_noise: int | None = Field(
        default=None,
        ge=0,
        le=102400,
        description="Adds noise to the image emulating photographic film noise, the higher the given number, the grainier the image will be. As an example, a value of 100 gives low noise whereas a value of 3200 gives a lot of noise. The default value is 0.",
    )
    dots: int | None = Field(
        default=None,
        ge=-1,
        le=1,
        description="Enables or disables dots generation. Use -1 for the default (encoder chooses), 0 to disable, 1 to enable.",
    )
    patches: int | None = Field(
        default=None,
        ge=-1,
        le=1,
        description="Enables or disables patches generation. Use -1 for the default (encoder chooses), 0 to disable, 1 to enable.",
    )
    epf: int | None = Field(
        default=None,
        ge=-1,
        le=3,
        description="Edge preserving filter level, -1 to 3. Use -1 for the default (encoder chooses), 0 to 3 to set a strength.",
    )
    gaborish: int | None = Field(
        default=None,
        ge=-1,
        le=1,
        description="Enables or disables the gaborish filter. Use -1 for the default (encoder chooses), 0 to disable, 1 to enable.",
    )
    modular: int | None = Field(
        default=None,
        ge=-1,
        le=1,
        description="Enables modular encoding. Use -1 for default (encoder chooses), 0 to enforce VarDCT mode (e.g. for photographic images), 1 to enforce modular mode (e.g. for lossless images).",
    )
    group_order: int | None = Field(
        default=None,
        ge=-1,
        le=1,
        description="Determines the order in which 256x256 regions are stored in the codestream for progressive rendering. Use -1 for the encoder default, 0 for scanline order, 1 for center-first order.",
    )
    responsive: int | None = Field(
        default=None,
        ge=-1,
        le=1,
        description="Enables or disables progressive encoding for modular mode. Use -1 for the encoder default, 0 to disable, 1 to enable.",
    )
    progressive_ac: int | None = Field(
        default=None,
        ge=-1,
        le=1,
        description="Set the progressive mode for the AC coefficients of VarDCT, using spectral progression from the DCT coefficients. Use -1 for the encoder default, 0 to disable, 1 to enable.",
    )
    qprogressive_ac: int | None = Field(
        default=None,
        ge=-1,
        le=1,
        description="Set the progressive mode for the AC coefficients of VarDCT, using quantization of the least significant bits. Use -1 for the encoder default, 0 to disable, 1 to enable.",
    )
    progressive_dc: int | None = Field(
        default=None,
        ge=-1,
        le=2,
        description="Set the progressive mode using lower-resolution DC images for VarDCT. Use -1 for the encoder default, 0 to disable, 1 to have an extra 64x64 lower resolution pass, 2 to have a 512x512 and 64x64 lower resolution pass.",
    )
    channel_colors_global_percent: int | None = Field(
        default=None,
        ge=-1,
        le=100,
        description="Use Global channel palette if the amount of colors is smaller than this percentage of range. Use 0-100 to set an explicit percentage, -1 to use the encoder default. Used for modular encoding.",
    )
    channel_colors_group_percent: int | None = Field(
        default=None,
        ge=-1,
        le=100,
        description="Use Local (per-group) channel palette if the amount of colors is smaller than this percentage of range. Use 0-100 to set an explicit percentage, -1 to use the encoder default. Used for modular encoding.",
    )
    palette_colors: int | None = Field(
        default=None,
        ge=-1,
        le=70913,
        description="Use color palette if amount of colors is smaller than or equal to this amount, or -1 to use the encoder default. Used for modular encoding.",
    )
    lossy_palette: int | None = Field(
        default=None,
        ge=-1,
        le=1,
        description="Enables or disables delta palette. Use -1 for the default (encoder chooses), 0 to disable, 1 to enable. Used in modular mode.",
    )
    color_transform: int | None = Field(
        default=None,
        ge=-1,
        le=2,
        description="Color transform for internal encoding: -1 = default, 0=XYB, 1=none (RGB), 2=YCbCr. The XYB setting performs the forward XYB transform.",
    )
    modular_color_space: int | None = Field(
        default=None,
        ge=-1,
        le=41,
        description="Reversible color transform for modular encoding: -1=default, 0-41=RCT index, e.g. index 0 = none, index 6 = YCoCg. If this option is set to a non-default value, the RCT will be globally applied to the whole frame.",
    )
    modular_group_size: int | None = Field(
        default=None,
        ge=-1,
        le=3,
        description="Group size for modular encoding: -1=default, 0=128, 1=256, 2=512, 3=1024.",
    )
    modular_predictor: int | None = Field(
        default=None,
        ge=-1,
        le=15,
        description="Predictor for modular encoding. -1 = default, 0=zero, 1=left, 2=top, 3=avg0, 4=select, 5=gradient, 6=weighted, 7=topright, 8=topleft, 9=leftleft, 10=avg1, 11=avg2, 12=avg3, 13=toptop predictive average 14=mix 5 and 6, 15=mix everything.",
    )
    modular_ma_tree_learning_percent: int | None = Field(
        default=None,
        ge=-1,
        le=1000,
        description="Fraction of pixels used to learn MA trees as a percentage. -1 = default, 0 = no MA and fast decode, 50 = default value, 100 = all, values above 100 are also permitted. Higher values use more encoder memory.",
    )
    modular_nb_prev_channels: int | None = Field(
        default=None,
        ge=-1,
        le=11,
        description="Number of extra (previous-channel) MA tree properties to use. -1 = default, 0-11 = valid values.",
    )
    buffering: int | None = Field(
        default=None,
        ge=-1,
        le=3,
        description="Control what kind of input buffering is used, when using chunked image frames. When using streaming input the encoder minimizes memory usage, potentially at a cost in compression density (though not necessarily).",
    )
    disable_perceptual_heuristics: int | None = Field(
        default=None,
        ge=0,
        le=1,
        description="Disable perceptual optimizations. 0 = optimizations enabled (default), 1 = optimizations disabled.",
    )


class ZenjxlEncode(_Settings):
    codec: Literal["zenjxl-encode"] = "zenjxl-encode"
    distance: float | None = Field(
        default=None,
        ge=0.01,
        le=25,
        description="Create with butteraugli distance (1.0 = high quality). Default effort 7.",
    )
    effort: int | None = Field(
        default=None,
        ge=1,
        le=13,
        description="Set effort level (1–12). Higher effort = slower, better compression.",
    )
    mode: Literal["reference", "experimental"] | None = Field(
        default=None,
        description="Set encoder mode (default: EncoderMode::Reference). Reference matches libjxl's algorithm choices for comparable output. Experimental enables encoder-specific improvements.",
    )
    strategy: Literal["libjxl", "lean-faster", "zenjxl", "aggressive"] | None = Field(
        default=None,
        description="W44-128 (Chunk B) — set the encoder compatibility / improvements bundle. Default EncoderStrategy::Zenjxl reproduces what we ship today (every per-image content gate auto-fires per its documented discriminator).",
    )
    tuning: (
        Literal["standard", "balanced", "butteraugli", "ssim2", "zensim", "cvvdp"]
        | None
    ) = Field(
        default=None,
        description="Select a perceptual rate-distortion tuning target for lossy encoding. Defaults to LossyTuning::Standard. Order-independent with Self::with_effort and Self::with_strategy.",
    )
    epf_level: int | None = Field(
        default=None,
        ge=-1,
        le=3,
        description="Override the edge-preserving filter (EPF) iteration count. Mirrors libjxl cjxl --epf -1..3 and the JXL_ENC_FRAME_SETTING_EPF C API knob (enc_frame.cc:284-285).",
    )
    noise: bool | None = Field(
        default=None,
        description="Enable/disable content-estimated noise synthesis (default: false). When true, the encoder scans flat XYB patches, fits an 8-point noise LUT via SCG optimisation, and emits a noise header.",
    )
    photon_noise_iso: float | None = Field(
        default=None,
        ge=0,
        le=100000,
        description="Synthesise noise from an ISO value (matches libjxl --photon_noise=ISO).",
    )
    denoise: bool | None = Field(
        default=None,
        description="Enable/disable Wiener denoising pre-filter (default: false). Implies noise.",
    )
    dot_detection: bool | None = Field(
        default=None,
        description="Enable libjxl-style **dot detection** (refs #19). Default true, mirroring libjxl's Override::kDefault semantics for --dots (tools/cjxl_main.cc:363-367 + enc_patch_dictionary.cc:632-643).",
    )
    resampling: Literal["1", "2", "4", "8"] | None = Field(
        default=None,
        description="Set the decoder upsampling factor (refs #12). factor must be one of 1, 2, 4, or 8 (the JPEG XL spec's permitted values). Any other value is silently clamped to 1 (a future revision may surface a ValidationError). Default 1 (no resampling).",
    )
    auto_resampling: bool | None = Field(
        default=None,
        description="Pin libjxl's auto-resample-at-d≥10 rule on or off (refs #12, #101).",
    )
    faster_decoding: int | None = Field(
        default=None,
        ge=0,
        le=4,
        description="Bias the VarDCT encode toward simpler bitstreams that decode faster, at the cost of compression. Mirrors libjxl cjxl --faster_decoding 0..4 (cparams.decoding_speed_tier[libjxl-cparams]). Values are clamped to 0..=MAX_FASTER_DECODING.",
    )
    progressive: Literal["single", "spectral", "quantized-ac"] | None = Field(
        default=None,
        description="Set progressive encoding mode (default: ProgressiveMode::Single). Progressive encoding splits AC coefficients across multiple passes, allowing decoders to render coarse previews before the full file is received.",
    )
    progressive_dc: int | None = Field(
        default=None,
        ge=0,
        le=2,
        description="Explicit progressive_dc level. Mirrors libjxl cjxl --progressive_dc 0..2. - 0: no progressive DC (default). - 1: one LfFrame ahead of the main VarDCT frame (same as Self::with_lf_frame(true)). - 2: two nested LfFrames (libjxl path",
    )
    center_first: bool | None = Field(
        default=None,
        description="Reorder AC groups in the multi-group TOC by concentric-square distance from the image center (closes #14).",
    )


class ZenjxlLosslessEncode(_Settings):
    codec: Literal["zenjxl-lossless-encode"] = "zenjxl-lossless-encode"
    effort: int | None = Field(
        default=None,
        ge=1,
        le=13,
        description="Set effort level (1–12). Higher effort = slower, better compression.",
    )
    mode: Literal["reference", "experimental"] | None = Field(
        default=None,
        description="Set encoder mode (default: EncoderMode::Reference). Reference matches libjxl's algorithm choices for comparable output. Experimental enables encoder-specific improvements.",
    )
    strategy: Literal["libjxl", "lean-faster", "zenjxl", "aggressive"] | None = Field(
        default=None,
        description="Select the divergence bundle for this lossless encode. Zen strategies retain cost-based tree self-repair and the large-image tree-bucket reduction.",
    )
    sectioned_trees: Literal["auto", "off", "on", "hybrid"] | None = Field(
        default=None,
        description="Sectioned local-tree mode selection — see SectionedTrees. Additive knob (imazen/jxl-encoder#96); Auto is the default and keeps ordinary encodes byte-identical.",
    )
    faster_decoding: int | None = Field(
        default=None,
        ge=0,
        le=4,
        description="Bias the modular encode toward simpler bitstreams that decode faster, at the cost of compression. Mirrors libjxl cjxl --faster_decoding 0..4 (cparams.decoding_speed_tier[libjxl-cparams]). Values are clamped to 0..=MAX_FASTER_DECODING.",
    )
    fast_decode: bool | None = Field(
        default=None,
        description="Shape the bitstream for the fastest lossless *decoding*. Every channel is coded with one fixed Gradient predictor and no MA tree, using prefix (Huffman) codes without LZ77, patches or squeeze.",
    )
    group_size: int | None = Field(
        default=None,
        ge=0,
        le=3,
        description="Sets the modular group-size knob (libjxl cjxl -g 0..3, cparams.modular_group_size_shift[libjxl-cparams]).",
    )
    squeeze: bool | None = Field(
        default=None,
        description="Enable/disable squeeze (Haar wavelet) transform (default: false). Squeeze is disabled by default because tree learning provides better compression on both photos and screenshots. Squeeze can still be enabled via .with_squeeze(true)",
    )
    tree_sample_fraction: float | None = Field(
        default=None,
        ge=0,
        le=1,
        description="Override the tree-learning pixel sampling fraction (refs #23). Tree learning at e7 walks a fraction of the image's pixels to build the per-context histogram used for split selection.",
    )
    predictor: int | None = Field(
        default=None,
        ge=0,
        le=15,
        description="Force a fixed modular predictor (CLI passthrough — mirrors libjxl cjxl -P / --modular_predictor). None (default) lets the MA tree learner pick. Some(n)",
    )
    palette_colors: int | None = Field(
        default=None,
        ge=0,
        le=70913,
        description="Override the palette-transform colour cap (CLI passthrough — mirrors libjxl cjxl --modular_palette_colors). None (default) keeps the built-in crate::modular::palette::MAX_PALETTE_COLORS (1024). Some(0) disables palette detection. Some(n)",
    )
    lossy_palette: bool | None = Field(
        default=None,
        description="Enable/disable lossy delta palette (default: false). When enabled, uses quantized palette with delta entries and error diffusion for near-lossless encoding.",
    )


class ZenjxlDecode(_Settings):
    codec: Literal["zenjxl-decode"] = "zenjxl-decode"


class ZuneJpegxlEncode(_Settings):
    codec: Literal["zune-jpegxl-encode"] = "zune-jpegxl-encode"
    effort: int | None = Field(default=None, ge=0, le=127)


AnySettings = Annotated[
    NullCppDecode
    | NullCppEncode
    | NullRustDecode
    | NullRustEncode
    | GamutJpegEncode
    | GamutJpegLosslessEncode
    | GamutJpegDecode
    | ImageJpegEncode
    | JpegDecoderDecode
    | JpegEncoderEncode
    | JpegliDecode
    | JpegliEncode
    | LibjpegTurboDecode
    | LibjpegTurboEncode
    | MozjpegDecode
    | MozjpegEncode
    | ZenjpegEncode
    | ZenjpegDecode
    | ZuneJpegDecode
    | GamutPngEncode
    | GamutPngDecode
    | ImagePngDecode
    | ImagePngEncode
    | LibpngDecode
    | LibpngEncode
    | OxipngEncode
    | SpngDecode
    | SpngEncode
    | ZenpngEncode
    | ZenpngDecode
    | ZunePngDecode
    | ZunePngEncode
    | GamutWebpEncode
    | GamutWebpLosslessEncode
    | GamutWebpDecode
    | ImageWebpDecode
    | ImageWebpEncode
    | LibwebpDecode
    | LibwebpEncode
    | ZenwebpEncode
    | ZenwebpLosslessEncode
    | ZenwebpDecode
    | Dav1dDecode
    | GamutAvifEncode
    | GamutAvifDecode
    | LibavifDecode
    | LibavifEncode
    | Libgav1Decode
    | Rav1dDecode
    | Rav1eEncode
    | SvtAv1Encode
    | ZenavifEncode
    | ZenavifDecode
    | GamutJxlEncode
    | GamutJxlPureEncode
    | GamutJxlDecode
    | GamutMeridianEncode
    | JixelEncode
    | JxlOxideDecode
    | JxlRsDecode
    | LibjxlDecode
    | LibjxlEncode
    | ZenjxlEncode
    | ZenjxlLosslessEncode
    | ZenjxlDecode
    | ZuneJpegxlEncode,
    Field(discriminator="codec"),
]
