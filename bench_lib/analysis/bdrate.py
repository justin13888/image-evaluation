"""How much smaller one encoder's files are at the same quality.

For each image, both encoders' size-versus-quality curves are interpolated and
compared over one fixed quality band, the same for every pair. An image counts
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
    band: tuple[float, float],
    seed: int = 0,
) -> Comparison:
    """Compare two encoders over the images they share."""
    if band[0] >= band[1]:
        raise ValueError(f"empty quality band {band}")
    images = sorted(test.keys() & reference.keys())
    total = len(test.keys() | reference.keys())
    ratios = [
        value
        for image in images
        if (value := image_log_ratio(test[image], reference[image], band)) is not None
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


Verdict = Literal["smaller", "larger", "no clear difference"]


def verdict(by_metric: Mapping[str, Comparison]) -> Verdict:
    """A claim needs every headline metric to agree, each with an interval that
    excludes zero. One metric alone may favour an encoder tuned for it."""
    directions = {c.direction for c in by_metric.values()}
    if len(by_metric) >= 2 and len(directions) == 1:
        (direction,) = directions
        if direction != "unclear":
            return direction
    return "no clear difference"
