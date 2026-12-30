"""The core study: the one that is published.

Every encoder is measured at the setting most people get, with its own defaults, and
with whatever its authors recommend for photos (``[[recommended]]`` in its
``codec.toml``). Lossy series vary quality; lossless ones vary effort."""

from bench_lib.catalog.model import Operation, Value
from bench_lib.catalog.registry import CODECS, PROJECTS
from bench_lib.catalog.settings import (
    GamutAvifEncode,
    GamutJpegEncode,
    GamutJpegLosslessEncode,
    GamutJxlEncode,
    GamutJxlPureEncode,
    GamutMeridianEncode,
    GamutPngEncode,
    GamutWebpEncode,
    GamutWebpLosslessEncode,
    ImageJpegEncode,
    ImagePngEncode,
    ImageWebpEncode,
    JixelEncode,
    JpegEncoderEncode,
    JpegliEncode,
    LibavifEncode,
    LibjpegTurboEncode,
    LibjxlEncode,
    LibpngEncode,
    LibwebpEncode,
    MozjpegEncode,
    OxipngEncode,
    Rav1eEncode,
    SpngEncode,
    SvtAv1Encode,
    ZenavifEncode,
    ZenjpegEncode,
    ZenjxlEncode,
    ZenjxlLosslessEncode,
    ZenpngEncode,
    ZenwebpEncode,
    ZenwebpLosslessEncode,
    ZuneJpegxlEncode,
    ZunePngEncode,
)
from bench_lib.study.model import Effort, Inputs, Role, Series, Study

# From low to high quality. The ends reach past every range that is compared, on
# ordinary photos: a photo that a curve does not cover is left out of a comparison.
JPEG = (5, 10, 20, 30, 40, 50, 60, 70, 80, 85, 90, 95, 98)
WEBP = (5, 10, 20, 30, 40, 50, 60, 70, 75, 80, 90, 95, 98)
AVIF = (10, 20, 30, 40, 50, 60, 65, 70, 80, 90, 95)
# Distance: 1 is meant to be the first where nobody sees a difference.
JXL = (20.0, 15.0, 12.0, 10.0, 8.0, 6.0, 5.0, 4.0, 3.0, 2.0, 1.5, 1.0, 0.75, 0.5, 0.25, 0.1)  # fmt: skip


def _with(
    base: Series,
    tag: str,
    about: str,
    settings: dict[str, Value],
    role: Role = "variant",
    source: str = "",
    scored_by: str | None = None,
) -> Series:
    """``base`` with some settings changed. A wrong name or value is an error."""
    given = base.settings.model_dump(exclude_none=True) | settings
    return Series(
        name=f"{base.name}@{tag}",
        settings=type(base.settings).model_validate(given),
        axis=base.axis,
        values=base.values,
        lossless=base.lossless,
        role=role,
        about=about,
        source=source,
        scored_by=scored_by or base.scored_by,
    )


def _speeds(base: Series, setting: str, fast: Value, slow: Value) -> list[Series]:
    """``base``, with a faster and a slower series around it."""
    usual = base.settings.given()[setting]
    faster, slower = (
        _with(
            base,
            f"{setting}-{value}",
            f"{word} than the usual {setting} {usual}",
            role="speed",
            settings={setting: value},
        )
        for value, word in ((fast, "Faster"), (slow, "Slower"))
    )
    return [
        faster,
        base.model_copy(update={"harder_than": faster.name}),
        slower.model_copy(update={"harder_than": base.name}),
    ]


def _jpeg() -> list[Series]:
    def series(name, settings) -> Series:
        return Series(name=name, settings=settings, axis="quality", values=JPEG)

    mozjpeg = series(
        "mozjpeg-encode",
        MozjpegEncode(
            quality=80,
            progressive=True,
            subsampling="420",
            trellis_quant=True,
            trellis_quant_dc=True,
        ),
    )
    jpegli = series(
        "jpegli-encode",
        JpegliEncode(
            quality=80,
            quality_control="distance",
            progressive_level=2,
            subsampling="420",
            color="ycbcr",
        ),
    )
    gamut = series(
        "gamut-jpeg-encode",
        GamutJpegEncode(
            quality=80,
            jpegli=True,
            adaptive_quantization=True,
            process="progressive-mozjpeg",
            subsampling="420",
            color="ycbcr",
        ),
    )
    return [
        series(
            "libjpeg-turbo-encode",
            LibjpegTurboEncode(quality=80, progressive=True, subsampling="420"),
        ),
        mozjpeg,
        _with(
            mozjpeg,
            "trellis-off",
            "Without trellis quantization, which is on by default",
            settings={"trellis_quant": False, "trellis_quant_dc": False},
        ),
        jpegli,
        Series(
            name="jpegli-encode@xyb",
            settings=JpegliEncode(
                quality=80,
                quality_control="distance",
                progressive_level=2,
                color="xyb",
            ),
            axis="quality",
            values=JPEG,
            role="variant",
            about="In XYB, a colour space made for how people see",
            scored_by="jpegli-decode",
        ),
        series(
            "jpeg-encoder-encode",
            JpegEncoderEncode(quality=80, progressive=True, subsampling="420"),
        ),
        series("image-jpeg-encode", ImageJpegEncode(quality=80)),
        gamut,
        Series(
            name="gamut-jpeg-encode@trellis",
            settings=GamutJpegEncode(
                quality=80,
                trellis="adaptive",
                process="progressive-mozjpeg",
                subsampling="420",
                color="ycbcr",
            ),
            axis="quality",
            values=JPEG,
            role="variant",
            about="libjpeg's quality scale and trellis quantization, not jpegli's",
        ),
        _with(
            gamut,
            "xyb",
            "In XYB, a colour space made for how people see",
            settings={"color": "xyb", "adaptive_quantization": False},
            scored_by="jpegli-decode",
        ),
        series(
            "zenjpeg-encode",
            ZenjpegEncode(quality=80.0, scans="progressive", subsampling="420"),
        ),
        _lossless(
            "libjpeg-turbo-lossless-encode",
            LibjpegTurboEncode(lossless_predictor=1),
            "lossless_predictor",
            range(1, 8),
            about="Browsers cannot show lossless JPEG files",
        ),
        _lossless(
            "gamut-jpeg-lossless-encode",
            GamutJpegLosslessEncode(predictor="1"),
            "predictor",
            tuple("1234567"),
            about="Browsers cannot show lossless JPEG files",
        ),
    ]


def _lossless(name, settings, axis=None, values=(), about="") -> Series:
    """``values`` from the least effort to the most."""
    return Series(
        name=name,
        settings=settings,
        axis=axis,
        values=tuple(values),
        lossless=True,
        about=about,
    )


def _png() -> list[Series]:
    return [
        _lossless(
            "libpng-encode", LibpngEncode(compression=6), "compression", range(10)
        ),
        _lossless("spng-encode", SpngEncode(compression=6), "compression", range(10)),
        _lossless(
            "image-png-encode",
            ImagePngEncode(compression="default", filter="adaptive"),
            "compression",
            ("fast", "default", "best"),
        ),
        _lossless(
            "zune-png-encode",
            ZunePngEncode(compression="balanced"),
            "compression",
            ("none", "fastest", "fast", "balanced", "high"),
        ),
        _lossless("gamut-png-encode", GamutPngEncode(effort=1), "effort", range(4)),
        # The next named level needs several minutes for each megapixel.
        _lossless(
            "zenpng-encode",
            ZenpngEncode(effort=13),
            "effort",
            (0, 1, 2, 7, 13, 17, 19, 22, 24),
        ),
        _lossless("oxipng-encode", OxipngEncode(level=2), "level", (0, 2, 4, 6)),
    ]


def _webp() -> list[Series]:
    def series(name, settings) -> Series:
        return Series(name=name, settings=settings, axis="quality", values=WEBP)

    def lossless(name, settings) -> Series:
        return _lossless(name, settings, "method", range(7))

    return [
        *_speeds(
            series(
                "libwebp-encode", LibwebpEncode(quality=75.0, method=4, lossless=False)
            ),
            "method",
            1,
            6,
        ),
        *_speeds(
            series("gamut-webp-encode", GamutWebpEncode(quality=75, method=4)),
            "method",
            1,
            6,
        ),
        *_speeds(
            series("zenwebp-encode", ZenwebpEncode(quality=75.0, method=4)),
            "method",
            1,
            6,
        ),
        series("image-webp-lossy-encode", ImageWebpEncode(quality=75)),
        # Quality is how hard a lossless encoder searches.
        lossless(
            "libwebp-lossless-encode",
            LibwebpEncode(quality=100.0, method=4, lossless=True),
        ),
        lossless(
            "gamut-webp-lossless-encode", GamutWebpLosslessEncode(quality=100, method=4)
        ),
        lossless(
            "zenwebp-lossless-encode", ZenwebpLosslessEncode(quality=100.0, method=4)
        ),
        _lossless("image-webp-encode", ImageWebpEncode()),
    ]


def _avif() -> list[Series]:
    def series(name, settings) -> Series:
        return Series(name=name, settings=settings, axis="quality", values=AVIF)

    # libavif picks tune=iq for photos by itself.
    libavif = series(
        "libavif-encode", LibavifEncode(quality=65, speed=6, yuv="420", tune="iq")
    )
    zenavif = Series(
        name="zenavif-encode",
        settings=ZenavifEncode(quality=75.0, speed=4),
        axis="quality",
        values=(5, *AVIF[:-3], 75, *AVIF[-3:], 98),  # its default is 75
    )
    svt = series("svt-av1-encode", SvtAv1Encode(quality=65, speed=6, tune="psnr"))
    return [
        *_speeds(libavif, "speed", 9, 3),
        _with(
            libavif,
            "tune-ssim",
            "Tuned for SSIM, as libavif did before version 1.3",
            settings={"tune": "ssim"},
        ),
        *_speeds(svt, "speed", 9, 3),
        _with(
            svt,
            "tune-iq",
            "Its mode for still images",
            settings={"tune": "iq"},
        ),
        *_speeds(
            series("rav1e-encode", Rav1eEncode(quality=65, speed=6, chroma="420")),
            "speed",
            9,
            3,
        ),
        *_speeds(
            series(
                "gamut-avif-encode", GamutAvifEncode(quality=65, effort=2, chroma="420")
            ),
            "effort",
            0,
            3,
        ),
        *_speeds(zenavif, "speed", 6, 2),
        _with(
            zenavif,
            "chroma-420",
            "With less colour detail, like the other AVIF encoders here",
            settings={"chroma": "420"},
        ),
        _with(
            zenavif,
            "tune-still-image",
            "SVT-AV1's mode for still images, with 4:2:0 like there",
            settings={"tune": "still-image", "chroma": "420"},
        ),
        _with(
            zenavif,
            "backend-ravif",
            "With its other encoder, a fork of rav1e, at its fastest",
            settings={"backend": "ravif", "speed": 10},
        ),
        _lossless(
            "libavif-lossless-encode",
            LibavifEncode(quality=100, speed=6, yuv="444", matrix="identity"),
            "speed",
            (10, 8, 6, 4, 2, 0),
        ),
        _lossless(
            "gamut-avif-lossless-encode",
            GamutAvifEncode(lossless=True, effort=2),
            "effort",
            range(4),
        ),
        _lossless(
            "zenavif-lossless-encode",
            ZenavifEncode(lossless=True, color="rgb", speed=4),
            "speed",
            (10, 8, 6, 4, 2, 1),
        ),
    ]


def _jxl() -> list[Series]:
    def series(name, settings) -> Series:
        return Series(name=name, settings=settings, axis="distance", values=JXL)

    libjxl = series("libjxl-encode", LibjxlEncode(distance=1.0, effort=7))
    return [
        *_speeds(libjxl, "effort", 4, 9),
        _with(
            libjxl,
            "modular-on",
            "With the mode that is otherwise for lossless files",
            settings={"modular": 1},
        ),
        *_speeds(
            series("gamut-jxl-encode", GamutJxlEncode(distance=1.0, effort=7)),
            "effort",
            4,
            9,
        ),
        Series(
            name="gamut-meridian-encode",
            settings=GamutMeridianEncode(distance=1.0),
            axis="distance",
            values=tuple(d for d in JXL if 0.5 <= d <= 2.0),  # all it codes
        ),
        *_speeds(
            series("jixel-encode", JixelEncode(distance=1.0, effort="3")),
            "effort",
            "2",
            "6",
        ),
        *_speeds(
            series("zenjxl-encode", ZenjxlEncode(distance=1.0, effort=7)),
            "effort",
            4,
            9,
        ),
        _lossless(
            "zenjxl-lossless-encode",
            ZenjxlLosslessEncode(effort=7),
            "effort",
            range(1, 10),
        ),
        _lossless(
            "libjxl-lossless-encode",
            LibjxlEncode(distance=0.0, effort=7),
            "effort",
            range(1, 10),
        ),
        _lossless(
            "gamut-jxl-lossless-encode",
            GamutJxlEncode(distance=0.0, effort=7),
            "effort",
            range(1, 10),
        ),
        _lossless("gamut-jxl-pure-encode", GamutJxlPureEncode()),
        _lossless(
            "jixel-lossless-encode",
            JixelEncode(distance=0.0, effort="3"),
            "effort",
            tuple("1234567"),
        ),
        _lossless(
            "zune-jpegxl-encode",
            ZuneJpegxlEncode(effort=4),
            "effort",
            (0, 4, 16, 64, 127),
        ),
    ]


def _recommended(series: list[Series]) -> list[Series]:
    """Adds what authors recommend. A series that already does so is marked."""
    out = list(series)
    for project in PROJECTS.values():
        for advice in project.recommended:
            base = next(
                s
                for s in series
                if s.role == "usual"
                and s.settings.codec == advice.encoder
                and s.lossless == advice.lossless
            )
            made = _with(
                base,
                "recommended",
                advice.says,
                role="recommended",
                settings=advice.settings,
                source=advice.source,
            )
            if base.axis in advice.settings:  # one point, not a range
                made = made.model_copy(update={"axis": None, "values": ()})
            same = [i for i, s in enumerate(out) if s.settings == made.settings]
            if same:
                out[same[0]] = made.model_copy(update={"name": out[same[0]].name})
            else:
                out.append(made)
    return out


def _effort(series: list[Series]) -> Effort:
    """Every speed of the lossy encoders that have one, fastest first."""
    speeds: dict[str, tuple[str, tuple[Value, ...]]] = {
        "libavif-encode": ("speed", (10, 8, 6, 4, 2, 0)),
        "svt-av1-encode": ("speed", (10, 8, 6, 4, 2, 0)),
        "rav1e-encode": ("speed", (10, 8, 6, 4, 2, 0)),
        "gamut-avif-encode": ("effort", (0, 1, 2, 3)),
        "zenavif-encode": ("speed", (10, 8, 6, 4, 2, 1)),
        "libjxl-encode": ("effort", (1, 3, 5, 7, 9)),
        "gamut-jxl-encode": ("effort", (1, 3, 5, 7, 9)),
        "zenjxl-encode": ("effort", (1, 3, 5, 7, 9)),
        "jixel-encode": ("effort", tuple("1234567")),
        "libwebp-encode": ("method", (0, 2, 4, 6)),
        "gamut-webp-encode": ("method", (0, 2, 4, 6)),
        "zenwebp-encode": ("method", (0, 2, 4, 6)),
    }
    return Effort(
        series=tuple(
            Series(name=s.name, settings=s.settings, axis=axis, values=values)
            for s in series
            if s.name in speeds
            for axis, values in [speeds[s.name]]
        )
    )


# What the decoders are given: each format's usual encoder, lossy and lossless.
_INPUTS = {
    "libjpeg-turbo-encode": None,
    "libjpeg-turbo-lossless-encode": "lossless-jpeg",
    "libpng-encode": None,
    "libwebp-encode": None,
    "libwebp-lossless-encode": None,
    "libavif-encode": None,
    "libavif-lossless-encode": None,
    "libjxl-encode": None,
    "libjxl-lossless-encode": None,
}


def core(dataset: str = "mirrorless-raw-2048") -> Study:
    series = _recommended([*_jpeg(), *_webp(), *_avif(), *_jxl(), *_png()])
    made = {s.name: s for s in series}
    # jpegli's decoder is not a codec under test: it only makes XYB files comparable.
    only_scoring = {s.scored_by for s in series}
    return Study(
        name="core",
        about="Every codec, as its authors intended",
        dataset=dataset,
        encoders=tuple(series),
        decoders=tuple(
            name
            for name, codec in CODECS.items()
            if codec.operation == Operation.DECODE
            and codec.format
            and name not in only_scoring
        ),
        inputs=tuple(
            Inputs(
                made_by=made[name].some(3).model_copy(update={"harder_than": None}),
                needs=needs,
            )
            for name, needs in _INPUTS.items()
        ),
    )


def core_effort() -> Effort:
    return _effort(list(core().encoders))
