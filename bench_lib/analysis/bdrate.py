"""How much smaller one encoder's files are at the same quality.

For each image, both encoders' size-versus-quality curves are interpolated and
compared over a quality band fixed beforehand, the same for every encoder. An image counts
only if both curves cover the whole band: nothing is extrapolated, and the number
of images left out is always reported. The interval comes from resampling
images, because the open question is how far a result carries to other photos."""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Literal, Optional

import numpy as np
from scipy.interpolate import PchipInterpolator

# (bits per pixel, quality score), one per quality setting.
Curve = Sequence[tuple[float, float]]

BOOTSTRAP_SAMPLES = 10_000
CONFIDENCE = 0.95
# Below this many images an interval says more about luck than about encoders.
MIN_IMAGES = 8


def _log_rate(curve: Curve) -> Optional[tuple[np.ndarray, np.ndarray]]:
    """Quality and log size, strictly increasing in both.

    Points that cost more without scoring higher are dropped: nobody would pick
    those settings, and a curve must be single-valued to be compared."""
    points = [
        (q, math.log(r))
        for r, q in curve
        if r > 0 and math.isfinite(r) and math.isfinite(q)
    ]
    best: list[tuple[float, float]] = []
    for q, rate in sorted(points, key=lambda p: (p[1], -p[0])):
        if not best or q > best[-1][0]:
            best.append((q, rate))
    if len(best) < 3:
        return None
    quality, rate = np.array(best).T
    return quality, rate


def image_log_ratio(
    test: Curve, reference: Curve, band: tuple[float, float]
) -> Optional[float]:
    """Mean log(size ratio) over ``band``, or None if a curve does not cover it."""
    low, high = band
    if low >= high:
        raise ValueError(f"empty quality band {band}")
    integrals = []
    for curve in (test, reference):
        fitted = _log_rate(curve)
        if fitted is None:
            return None
        quality, rate = fitted
        if quality[0] > low or quality[-1] < high:
            return None
        # Monotone cubic pieces: no overshoot between points, unlike one cubic
        # through the whole curve.
        integrals.append(float(PchipInterpolator(quality, rate).integrate(low, high)))
    return (integrals[0] - integrals[1]) / (high - low)


def covered(curve: Curve) -> Optional[tuple[float, float]]:
    """The lowest and highest score a curve reaches."""
    fitted = _log_rate(curve)
    return None if fitted is None else (float(fitted[0][0]), float(fitted[0][-1]))


def rates_at(curve: Curve, scores: Sequence[float]) -> Optional[np.ndarray]:
    """Log size at each score, or None if the curve does not cover all of them."""
    fitted = _log_rate(curve)
    if fitted is None:
        return None
    quality, rate = fitted
    if quality[0] > min(scores) or quality[-1] < max(scores):
        return None
    return PchipInterpolator(quality, rate)(np.array(scores))


def translate(curve: Curve, at: float) -> Optional[float]:
    """Read ``y`` at ``x = at`` from (x, y) points; None outside them."""
    points = dict(sorted(curve))
    if len(points) < 3 or not min(points) <= at <= max(points):
        return None
    return float(PchipInterpolator(list(points), list(points.values()))(at))


@dataclass(frozen=True)
class Comparison:
    """Size change in percent; negative means the test encoder is smaller."""

    percent: Optional[float]
    low: Optional[float]
    high: Optional[float]
    images_used: int
    images_total: int

    @property
    def direction(self) -> Literal["smaller", "larger", "unclear"]:
        if self.low is None or self.high is None or self.images_used < MIN_IMAGES:
            return "unclear"
        if self.high < 0:
            return "smaller"
        return "larger" if self.low > 0 else "unclear"


def _percent(log_ratio: float) -> float:
    return 100.0 * (math.exp(log_ratio) - 1.0)


def compare(
    test: Mapping[str, Curve],
    reference: Mapping[str, Curve],
    bands: Mapping[str, tuple[float, float]],
    seed: int = 0,
) -> Comparison:
    """Compare two encoders over the images they share.

    ``bands`` gives each image's quality range. An image without one is left out,
    and counted as left out."""
    images = sorted(test.keys() & reference.keys())
    total = len(test.keys() | reference.keys())
    ratios = [
        value
        for image in images
        if image in bands
        and (value := image_log_ratio(test[image], reference[image], bands[image]))
        is not None
    ]
    if not ratios:
        return Comparison(None, None, None, 0, total)
    values = np.array(ratios)
    mean = float(values.mean())
    if len(values) < 2:
        return Comparison(_percent(mean), None, None, len(values), total)
    # A fixed seed: the same data must always give the same published interval.
    rng = np.random.default_rng(seed)
    picks = rng.integers(0, len(values), (BOOTSTRAP_SAMPLES, len(values)))
    tail = 50.0 * (1.0 - CONFIDENCE)
    low, high = np.percentile(values[picks].mean(axis=1), [tail, 100.0 - tail])
    return Comparison(
        _percent(mean), _percent(float(low)), _percent(float(high)), len(values), total
    )


Verdict = Literal[
    "smaller", "larger", "no clear difference", "too few images", "over the time limit"
]


def verdict(by_metric: Mapping[str, Comparison]) -> Verdict:
    """A claim needs every headline metric to agree, each with an interval that
    excludes zero. One metric alone may favour an encoder tuned for it."""
    if any(c.images_used < MIN_IMAGES for c in by_metric.values()):
        return "too few images"
    directions = {c.direction for c in by_metric.values()}
    if len(by_metric) >= 2 and len(directions) == 1:
        (direction,) = directions
        if direction != "unclear":
            return direction
    return "no clear difference"
