"""How much smaller one encoder's files are at the same quality.

For each image, both encoders' size-versus-quality curves are read at one exact
score, fixed beforehand and the same for every encoder. An image counts only if both
curves reach that score: nothing is extrapolated, and the number of images left out is
always reported. Scores are never averaged over a range, where two encoders could be
compared at different qualities. The interval comes from resampling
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


def image_log_ratio(test: Curve, reference: Curve, score: float) -> Optional[float]:
    """log(size ratio) at ``score``, or None if a curve does not reach it."""
    sizes = [rates_at(curve, [score]) for curve in (test, reference)]
    if sizes[0] is None or sizes[1] is None:
        return None
    return float(sizes[0][0] - sizes[1][0])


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
    # Monotone cubic pieces: no overshoot between points, unlike one cubic through
    # the whole curve.
    return PchipInterpolator(quality, rate)(np.array(scores))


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
    score: float,
    seed: int = 0,
) -> Comparison:
    """Compare two encoders at ``score``, over the images where both reach it."""
    images = sorted(test.keys() & reference.keys())
    total = len(test.keys() | reference.keys())
    ratios = [
        value
        for image in images
        if (value := image_log_ratio(test[image], reference[image], score)) is not None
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


def verdict(found: Comparison) -> Verdict:
    """What one metric says at one score. A claim needs enough images, and an interval
    that excludes zero. It holds for that metric only: an encoder may be tuned for it."""
    if found.images_used < MIN_IMAGES:
        return "too few images"
    return "no clear difference" if found.direction == "unclear" else found.direction
