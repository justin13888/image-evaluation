"""The columns of every table. ``./bench docs`` writes them for the site too, so a
page that uses a column that is gone does not compile."""

from typing import Literal, TypedDict

from bench_lib.analysis.compare import Verdict

Metric = Literal["ssimulacra2", "iw_ssim", "butteraugli"]
Role = Literal["usual", "variant", "speed", "recommended"]
Unfinished = Literal["failed", "over the time limit"]


class SizeRow(TypedDict):
    encoder: str
    format: str
    role: Role
    tuned_on: str
    against: str
    metric: Metric
    # The one score at which both encoders are compared, on that metric's own scale.
    score: float
    # Of this metric alone.
    verdict: Verdict
    percent: float | None
    low: float | None
    high: float | None
    images: str
    # Encodes that took too long, of all.
    over_limit: str


class QualityPoint(TypedDict):
    encoder: str
    format: str
    against: str
    ssimulacra2: float
    percent: float
    images: str


class RdPoint(TypedDict):
    # "all" is the average.
    photo: str
    encoder: str
    format: str
    setting: str
    bpp: float
    ssimulacra2: float
    iw_ssim: float
    butteraugli: float
    psnr: float | None
    # To encode, measured carefully. None: this setting was not timed.
    ms_per_megapixel: float | None
    timed_images: str


class SpeedRow(TypedDict):
    codec: str
    format: str
    operation: Literal["encode", "decode"]
    role: Role
    # Whether the file written or read keeps every pixel. Null codecs have none.
    lossless: bool | None
    setting: str
    # Whether it is the setting most people get.
    usual: bool
    verdict: Literal["timed"] | Unfinished
    megapixels_per_second: float | None
    spread_percent: float | None
    bytes_per_pixel: float | None
    images: str


class LosslessRow(TypedDict):
    encoder: str
    format: str
    setting: str
    verdict: Literal["identical", "pixels changed"] | Unfinished
    identical: str
    bpp: float | None
    images: str
    # To encode, measured carefully. None: this setting was not timed.
    ms_per_megapixel: float | None
    timed_images: str


class LosslessCheck(TypedDict):
    encoder: str
    format: str
    # Without those that took too long.
    files: int
    identical: int
    pixels_changed: int
    failed: int
    over_limit: int


class DecoderRow(TypedDict):
    decoder: str
    format: str
    input: Literal["lossless", "lossy"]
    verdict: (
        Literal["exact", "differs, as the format allows", "wrong pixels"] | Unfinished
    )
    exact: str
    largest_rgb_difference: int | None
    lowest_psnr: float | None


class CodecRow(TypedDict):
    name: str
    codec: str
    format: str
    operation: Literal["encode", "decode"]
    role: Role
    # None for a decoder.
    lossless: bool | None
    settings: str
    # The setting that is varied, and its values.
    varies: str
    about: str
    # Who recommends it.
    source: str
    tuned_on: str | None
    tuned_on_source: str | None
    measured: int
    over_limit: int
    failed: int


class ResultRow(TypedDict):
    encoder: str
    format: str
    setting: str
    settings: str
    photo: str
    megapixels: float | None
    lossless: bool
    bytes: int | None
    bpp: float | None
    ssimulacra2: float | None
    iw_ssim: float | None
    butteraugli: float | None
    psnr: float | None
    error: str | None


class Score(TypedDict):
    """An exact score at which sizes are compared."""

    metric: Metric
    score: float
    # As the metric's authors call it, or empty.
    name: str


class Photo(TypedDict):
    camera: str
    file: str
    sensor: str | None
    cfa: str | None
    iso: int | None
    recording: str | None
    scene: str | None


class Run(TypedDict):
    dataset: str
    dataset_description: str
    dataset_homepage: str | None
    dataset_license: str
    processing: list[str]
    photos: list[Photo]
    images: int
    image_names: list[str]
    measurements: int
    date: str
    commit: str
    cpu: str
    virtual_machine: bool | None
    # For one encode or decode, in seconds.
    limit_s: float
    libraries: dict[str, str]
    # Reasons not to quote these numbers yet.
    limits: list[str]


class Site(TypedDict):
    """Everything the site is built from."""

    run: Run
    scores: list[Score]
    # The usual encoder of each format.
    usual: dict[str, str]
    codecs: list[CodecRow]
    rate_distortion: list[RdPoint]
    sizes: list[SizeRow]
    sizes_in_format: list[SizeRow]
    by_quality: list[QualityPoint]
    lossless: list[LosslessRow]
    lossless_checks: list[LosslessCheck]
    speed: list[SpeedRow]
    decoders: list[DecoderRow]
