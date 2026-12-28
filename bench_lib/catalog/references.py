"""Which codec is the yardstick for each format, and what a correct decode means."""

from bench_lib.catalog.model import ImageFormat

# Turns an encoded file back into pixels, so its quality can be scored.
REFERENCE_DECODERS = {
    ImageFormat.JPEG: "libjpeg-turbo-decode",
    ImageFormat.PNG: "libpng-decode",
    ImageFormat.WEBP: "libwebp-decode",
    ImageFormat.AVIF: "libavif-decode",
    ImageFormat.JXL: "libjxl-decode",
}

# What most software already uses for each format.
USUAL_ENCODERS = {
    ImageFormat.JPEG: "libjpeg-turbo-encode",
    ImageFormat.PNG: "libpng-encode",
    ImageFormat.WEBP: "libwebp-encode",
    ImageFormat.AVIF: "libavif-encode",
    ImageFormat.JXL: "libjxl-encode",
}

# Lossy formats whose standard does not fix every pixel, so two correct decoders may
# differ slightly: JPEG only bounds the error of its inverse transform (ITU-T T.81
# Annex A), and the one of JPEG XL is in floating point. AV1 and VP8 fix theirs
# exactly, so there a difference is a defect.
INEXACT_FORMATS = frozenset({ImageFormat.JPEG, ImageFormat.JXL})

# AV1 fixes the decoded YCbCr planes but leaves the conversion to RGB open. So AVIF
# decoders are judged on their planes, which each writes with ``planes=true``. The
# difference in RGB is reported and never decides.
PLANE_JUDGED_FORMATS = frozenset({ImageFormat.AVIF})


def decode_judged_on_planes(format: str, basis: str) -> bool:
    """``basis`` is "source" for a file made without loss, else "golden"."""
    return basis == "golden" and format in PLANE_JUDGED_FORMATS


def decode_approx_expected(format: str, basis: str) -> bool:
    """Whether a decode may differ from the reference without being wrong."""
    return basis == "golden" and format in INEXACT_FORMATS
