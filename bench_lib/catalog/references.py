"""Which codec is the yardstick for each format, and what a correct decode means."""

from typing import Dict

from bench_lib.catalog.model import ImageFormat, ImageFormats, PPMImageFormat

REFERENCE_ENCODERS: Dict[ImageFormats, str] = {
    ImageFormat.JPEG: "libjpeg-turbo-encode",
    ImageFormat.PNG: "libpng-encode",
    ImageFormat.WEBP: "libwebp-encode",
    ImageFormat.AVIF: "libavif-encode",
    ImageFormat.JXL: "libjxl-encode",
    PPMImageFormat.PPM: "null-cpp-encode",
}


# Lossless reference encoders, used only to generate the *lossless* decode-path
# inputs for the decoder sweep: formats with both a lossy and a
# lossless mode (WebP VP8L, JXL distance-0) must exercise both decode paths, not
# just the lossy one from REFERENCE_ENCODERS. A format absent here has no separate
# lossless decode path — JPEG is lossy-only, PNG is already lossless-only (its sole
# REFERENCE_ENCODERS entry covers it), and AVIF has no lossless encoder yet.
LOSSLESS_REFERENCE_ENCODERS: Dict[ImageFormats, str] = {
    ImageFormat.WEBP: "libwebp-lossless-encode",
    ImageFormat.JXL: "libjxl-lossless-encode",
}


# Reference decoders, used to turn an encoded output back into a PPM so iqa-cli
# (which does not decode codec formats) can compare raw pixels against the
# source. One trusted decoder per format.
REFERENCE_DECODERS: Dict[ImageFormats, str] = {
    ImageFormat.JPEG: "libjpeg-turbo-decode",
    ImageFormat.PNG: "libpng-decode",
    ImageFormat.WEBP: "libwebp-decode",
    ImageFormat.AVIF: "libavif-decode",
    ImageFormat.JXL: "libjxl-decode",
}


# Lossy formats whose decode inverse transform is NON-normative: the spec does
# not fix an exact integer inverse transform, so two correct, independent
# decoders legitimately produce sub-LSB-different pixels. A decode that is *not*
# bit-exact versus the format's golden reference decoder is therefore EXPECTED
# here, not a defect:
#   JPEG - the IDCT is only accuracy-bounded (ITU-T T.81 Annex A / IEEE 1180),
#          never specified bit-for-bit, and chroma upsampling differs by decoder.
#   JXL  - the VarDCT inverse transform is floating-point, not bit-reproducible
#          across implementations.
# AV1/AVIF and VP8/WebP are deliberately ABSENT: their integer inverse transforms
# are normative, so every conformant decoder must match the reference bit-for-bit
# and a mismatch there IS a real defect. For AVIF that is judged on the decoded
# YCbCr planes, not on RGB (see ``PLANE_JUDGED_DECODE_FORMATS``). PNG is lossless
# (scored vs the source, not a golden decoder), so it never reaches this gate.
NON_NORMATIVE_LOSSY_DECODE_FORMATS: frozenset = frozenset(
    {ImageFormat.JPEG, ImageFormat.JXL}
)


# Formats whose decoders are judged on the decoded YCbCr planes. AV1 fixes those
# exactly but leaves the conversion to RGB (chroma upsampling, matrix, rounding)
# to the application, so two correct decoders may return different RGB. The RGB
# difference is reported next to the verdict and never decides it. Every decoder
# listed under these formats must honour ``--param planes=true``.
PLANE_JUDGED_DECODE_FORMATS: frozenset = frozenset({ImageFormat.AVIF})


def decode_judged_on_planes(format: str, basis: str) -> bool:
    """True when a decode row's correctness is its ``planes_exact`` field rather
    than its RGB ``bit_exact`` one (a lossy decode of a
    ``PLANE_JUDGED_DECODE_FORMATS`` format)."""
    return basis == "golden" and format in {
        f.value for f in PLANE_JUDGED_DECODE_FORMATS
    }


def decode_approx_expected(format: str, basis: str) -> bool:
    """True when a non-bit-exact decode is EXPECTED (faithful, not a defect).

    Holds only for a *lossy* decode (scored vs the format's ``golden`` reference
    decoder, ``basis == "golden"``) of a format whose inverse transform is
    non-normative (JPEG, JXL; see ``NON_NORMATIVE_LOSSY_DECODE_FORMATS``). A
    ``source``-basis decode (the lossless path: PNG always, the WebP/JXL lossless
    path) must always be bit-exact, as must a ``golden``-basis decode of a
    normative format (AV1/AVIF, VP8/WebP), so for those this returns ``False``. A
    finite PSNR is then a genuine failure, except where the YCbCr planes decide
    instead (see ``decode_judged_on_planes``)."""
    if basis != "golden":
        return False
    try:
        return ImageFormat(format) in NON_NORMATIVE_LOSSY_DECODE_FORMATS
    except ValueError:
        return False
