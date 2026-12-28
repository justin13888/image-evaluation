"""What each lossy encoder was tuned to score well on.

An encoder tuned on a metric has an advantage when judged by it. Showing this next
to the results lets a reader discount for it, and it is why a claim here needs
SSIMULACRA2 and IW-SSIM to agree: a search of every encoder's source found none
that is tuned on IW-SSIM (checked 2026-12-25)."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Target:
    tuned_on: str
    evidence: str


_LIBAOM = "https://aomedia.googlesource.com/aom/+/refs/tags/v3.12.0/CHANGELOG"
_SVT = "https://gitlab.com/AOMediaCodec/SVT-AV1/-/blob/master/Docs/Parameters.md"
_MOZJPEG = "https://github.com/mozilla/mozjpeg/blob/master/cjpeg.c"
_JPEGLI = "https://arxiv.org/abs/2403.18589"
_LIBJXL = "https://github.com/libjxl/libjxl/blob/main/doc/encode_effort.md"

TARGETS = {
    "libavif-encode": Target("SSIMULACRA2, then checked by eye (tune=iq)", _LIBAOM),
    "libavif-encode@tune-ssim": Target("SSIM", _LIBAOM),
    "libavif-encode@tune-ssimulacra2": Target("SSIMULACRA2", _LIBAOM),
    "libavif-encode@tune-psnr": Target("PSNR", _LIBAOM),
    "svt-av1-encode": Target("PSNR (its default)", _SVT),
    "svt-av1-encode@tune-iq": Target("Still images (tune=iq)", _SVT),
    "rav1e-encode": Target(
        "Its own psychovisual measure (its default)",
        "https://docs.rs/rav1e/0.8.1/rav1e/prelude/enum.Tune.html",
    ),
    "gamut-avif-encode": Target(
        "SSIMULACRA2",
        "https://github.com/visualcommons/gamut/blob/97234fcf75ba8c576b47c45cd9e2b883866cd9a3/crates/gamut-avif/STATUS.md",
    ),
    "mozjpeg-encode": Target("PSNR-HVS (its default)", _MOZJPEG),
    "jpegli-encode": Target("Butteraugli and SSIMULACRA", _JPEGLI),
    "libjxl-encode": Target("Butteraugli", _LIBJXL),
    "jixel-encode": Target(
        "SSIMULACRA2 (its default)",
        "https://docs.rs/jixel/0.6.0/jixel/enum.Arbiter.html",
    ),
    "zenjpeg-encode": Target(
        "Butteraugli and SSIMULACRA2",
        "https://docs.rs/crate/zenjpeg/0.8.2/source/src/encode/tuning.rs",
    ),
    "zenwebp-encode": Target(
        "Butteraugli and SSIMULACRA2",
        "https://docs.rs/crate/zenwebp/0.5.2/source/src/encoder/api.rs",
    ),
}


def tuned_on(encoder: str) -> str:
    """A variant shares its base encoder's target unless listed itself."""
    known = TARGETS.get(encoder) or TARGETS.get(encoder.split("@")[0])
    return known.tuned_on if known else "Not stated"
