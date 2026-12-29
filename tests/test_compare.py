import math

import pytest

from bench_lib.analysis.compare import Comparison, compare, image_log_ratio, verdict

SCORE = 75.0
RATES = [0.2, 0.4, 0.8, 1.6, 3.2]


def _curve(scale=1.0, shift=0.0):
    return [(r * scale, 70 + 16 * math.log2(r) + shift) for r in RATES]


def _images(scale, count=12, spread=0.0):
    return {f"i{n}": _curve(scale * (1 + spread * (-1) ** n)) for n in range(count)}


def test_constant_saving_is_recovered_exactly():
    result = compare(_images(0.8), _images(1.0), SCORE)
    assert result.percent == pytest.approx(-20.0)
    assert (result.low, result.high) == pytest.approx((-20.0, -20.0))
    assert result.direction == "smaller"


def test_an_encoder_against_itself_is_no_difference():
    result = compare(_images(1.0), _images(1.0), SCORE)
    assert result.percent == 0.0
    assert result.direction == "unclear"


def test_swapping_sides_inverts_the_ratio():
    a, b = _curve(0.7, 3.0), _curve(1.0)
    ratio, inverse = image_log_ratio(a, b, SCORE), image_log_ratio(b, a, SCORE)
    assert ratio is not None and inverse is not None
    assert ratio == pytest.approx(-inverse)


def test_uncovered_images_are_left_out_and_counted():
    test, reference = _images(0.8), _images(1.0)
    test["i0"] = [(r, q) for r, q in test["i0"] if q < 80]
    del test["i1"]
    result = compare(test, reference, SCORE)
    assert (result.images_used, result.images_total) == (10, 12)


def test_only_the_size_at_the_score_itself_counts():
    # Far better everywhere else, and the same where the two curves cross.
    crossing = [(r * 2 ** ((70 - q) / 32), q) for r, q in _curve()]
    for score, expected in (
        (70.0, 0.0),
        (86.0, 100 * (2**-0.5 - 1)),
        (54.0, 100 * (2**0.5 - 1)),
    ):
        images = {f"i{n}": crossing for n in range(9)}
        result = compare(images, _images(1.0, 9), score)
        assert result.percent == pytest.approx(expected, abs=1e-6)


def test_scores_below_zero_are_ordinary_points():
    low = [(0.05, -30.0), *_curve()]
    assert image_log_ratio(low, _curve(), SCORE) == pytest.approx(0.0, abs=1e-6)


def test_wasteful_settings_do_not_distort_the_curve():
    wasteful = [*_curve(), (2.5, 60.0)]
    assert image_log_ratio(wasteful, _curve(), SCORE) == pytest.approx(0.0)


def test_a_mixed_result_is_unclear():
    result = compare(_images(1.0, spread=0.3), _images(1.0), SCORE)
    assert result.low is not None and result.high is not None
    assert result.low < 0 < result.high
    assert result.direction == "unclear"


def test_few_images_never_make_a_claim():
    assert compare(_images(0.5, 4), _images(1.0, 4), SCORE).direction == "unclear"


def test_a_verdict_needs_a_clear_interval_over_enough_images():
    assert verdict(Comparison(-10, -12, -8, 20, 20)) == "smaller"
    assert verdict(Comparison(10, 8, 12, 20, 20)) == "larger"
    assert verdict(Comparison(-1, -3, 1, 20, 20)) == "no clear difference"
    assert verdict(Comparison(-10, -12, -8, 7, 20)) == "too few images"
