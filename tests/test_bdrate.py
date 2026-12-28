import math

import pytest

from bench_lib.analysis.bdrate import Comparison, compare, image_log_ratio, verdict

BAND = (50.0, 90.0)
BANDS = {f"i{n}": BAND for n in range(12)}
RATES = [0.2, 0.4, 0.8, 1.6, 3.2]


def _curve(scale=1.0, shift=0.0):
    return [(r * scale, 70 + 16 * math.log2(r) + shift) for r in RATES]


def _images(scale, count=12, spread=0.0):
    return {f"i{n}": _curve(scale * (1 + spread * (-1) ** n)) for n in range(count)}


def test_constant_saving_is_recovered_exactly():
    result = compare(_images(0.8), _images(1.0), BANDS)
    assert result.percent == pytest.approx(-20.0)
    assert (result.low, result.high) == pytest.approx((-20.0, -20.0))
    assert result.direction == "smaller"


def test_an_encoder_against_itself_is_no_difference():
    result = compare(_images(1.0), _images(1.0), BANDS)
    assert result.percent == 0.0
    assert result.direction == "unclear"


def test_swapping_sides_inverts_the_ratio():
    a, b = _curve(0.7, 3.0), _curve(1.0)
    ratio, inverse = image_log_ratio(a, b, BAND), image_log_ratio(b, a, BAND)
    assert ratio is not None and inverse is not None
    assert ratio == pytest.approx(-inverse)


def test_uncovered_images_are_left_out_and_counted():
    test, reference = _images(0.8), _images(1.0)
    test["i0"] = [(r, q) for r, q in test["i0"] if q < 80]
    del test["i1"]
    result = compare(test, reference, BANDS)
    assert (result.images_used, result.images_total) == (10, 12)


def test_an_image_without_a_range_is_left_out_and_counted():
    bands = {k: v for k, v in BANDS.items() if k != "i3"}
    result = compare(_images(0.8), _images(1.0), bands)
    assert (result.images_used, result.images_total) == (11, 12)


def test_scores_below_zero_are_ordinary_points():
    low = [(0.05, -30.0), *_curve()]
    assert image_log_ratio(low, _curve(), BAND) == pytest.approx(0.0, abs=1e-6)


def test_wasteful_settings_do_not_distort_the_curve():
    wasteful = [*_curve(), (2.5, 60.0)]
    assert image_log_ratio(wasteful, _curve(), BAND) == pytest.approx(0.0)


def test_a_mixed_result_is_unclear():
    result = compare(_images(1.0, spread=0.3), _images(1.0), BANDS)
    assert result.low is not None and result.high is not None
    assert result.low < 0 < result.high
    assert result.direction == "unclear"


def test_few_images_never_make_a_claim():
    assert compare(_images(0.5, 4), _images(1.0, 4), BANDS).direction == "unclear"


def test_verdict_needs_every_metric_to_agree():
    better = Comparison(-10, -12, -8, 20, 20)
    worse = Comparison(10, 8, 12, 20, 20)
    unclear = Comparison(-1, -3, 1, 20, 20)
    assert verdict({"a": better, "b": better}) == "smaller"
    assert verdict({"a": worse, "b": worse}) == "larger"
    for other in (worse, unclear):
        assert verdict({"a": better, "b": other}) == "no clear difference"
    assert verdict({"a": better}) == "no clear difference"


def test_too_few_images_is_not_called_a_tie():
    better, few = Comparison(-10, -12, -8, 20, 20), Comparison(-10, -12, -8, 7, 20)
    assert verdict({"a": better, "b": few}) == "too few images"
