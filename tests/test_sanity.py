"""Speed tables and the checks that warn about a broken measurement."""

import pytest
import sample_run

from bench_lib.analysis import sanity, tables

JPEG = "libjpeg-turbo-encode"
FAILED = sample_run.row(JPEG, JPEG, "quality-80", "a", error="crashed")
FINE = sample_run.row(JPEG, JPEG, "quality-80", "b")


def _write(tmp_path, times, rows=None):
    """``times``: {codec: (seconds, stddev)}, all on a 2 MP photo. No seconds: it did
    not finish."""
    lines = [
        {
            "name": name,
            "series": name,
            "role": "usual",
            "codec": name,
            "format": "jpeg",
            "type": "encode",
            "label": "quality-80",
            "source_path": "/x/a.ppm",
            "megapixels": 2.0,
            **({} if mean is None else {"mean": mean, "stddev": stddev}),
        }
        for name, (mean, stddev) in times.items()
    ]
    return sample_run.write(tmp_path, [FINE] if rows is None else rows, lines)


def test_speed_is_per_megapixel_and_memory_per_pixel(tmp_path):
    (row,) = tables.speed(_write(tmp_path, {"mozjpeg-encode": (0.5, 0.01)}))
    assert row["megapixels_per_second"] == pytest.approx(4.0)
    assert row["bytes_per_pixel"] == pytest.approx(5e4 * 1024 / 2e6)
    assert row["spread_percent"] == pytest.approx(2.0)


def test_a_codec_that_did_not_finish_has_no_speed_but_a_reason(tmp_path):
    slow = sample_run.row(JPEG, JPEG, "quality-80", "a", error="too long", slow=True)
    for rows, reason in ([slow], "over the time limit"), ([FAILED], "failed"):
        run = _write(tmp_path / reason, {JPEG: (None, None)}, rows)
        (row,) = tables.speed(run)
        assert row["verdict"] == reason
        assert row["megapixels_per_second"] is None
        assert row["images"] == "0/1"


def test_a_healthy_run_has_no_findings(tmp_path):
    times = {
        "null-cpp-encode": (0.001, 0),
        JPEG: (0.02, 0.0002),
        "jpegli-encode": (0.04, 0.0004),
        "mozjpeg-encode": (0.2, 0.002),
        "never-finished": (None, None),
    }
    assert sanity.check(_write(tmp_path, times)) == []


@pytest.mark.parametrize(
    ("times", "expected"),
    [
        ({"jpegli-encode": (0.9, 0), "mozjpeg-encode": (0.2, 0)}, "harness"),
        ({"mozjpeg-encode": (0.2, 0.04)}, "at 20%"),
        ({"null-cpp-encode": (0.1, 0), "a-encode": (0.2, 0)}, "nothing"),
        ({c: (t, 0) for c, t in (("a", 1), ("b", 1), ("c", 99))}, "c: 99 times"),
    ],
)
def test_each_problem_is_reported(tmp_path, times, expected):
    (finding,) = sanity.check(_write(tmp_path, times))
    assert expected in finding


def test_failures_are_reported_but_slow_ones_are_not_failures(tmp_path):
    slow = sample_run.row(JPEG, JPEG, "quality-80", "c", error="too long", slow=True)
    run = _write(tmp_path, {"a-encode": (0.2, 0)}, [FAILED, FINE, slow])
    assert sanity.check(run) == ["1 of 3 measurements failed"]


def test_changed_pixels_are_reported(tmp_path):
    name = "libpng-encode"
    bad = sample_run.row(name, name, "x", "a", lossless=True, bit_exact=False)
    (finding,) = sanity.check(_write(tmp_path, {"a-encode": (0.2, 0)}, [bad]))
    assert "pixels changed: libpng-encode" in finding
