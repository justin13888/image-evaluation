"""Speed tables and the checks that warn about a broken measurement."""

import csv
import json

import pytest

from bench_lib.analysis import sanity, tables
from bench_lib.execution.timing import _repeats


def _write(tmp_path, times, failed=0):
    """``times``: {(codec, threads): (seconds, stddev)}, all on a 2 MP image."""
    quality, performance = tmp_path / "quality", tmp_path / "performance"
    quality.mkdir()
    performance.mkdir()
    rows = [
        {
            "source_path": "/x/a.ppm",
            "megapixels": 2.0,
            "impl": "x",
            "lossless": False,
            "psnr": 40.0,
            "bit_exact": None,
            "error": "crashed" if n < failed else None,
        }
        for n in range(3)
    ]
    (quality / "metrics.json").write_text(json.dumps(rows))
    names = {
        (codec, threads): f"{codec} (jpeg, encode, quality-80, t{threads}, a.ppm)"
        for codec, threads in times
    }
    results = [
        {"command": names[key], "mean": mean, "stddev": stddev}
        for key, (mean, stddev) in times.items()
    ]
    (performance / "raw.json").write_text(json.dumps({"results": results}))
    with open(performance / "memory.csv", "w", newline="") as f:
        out = csv.writer(f)
        out.writerow(["name", "peak_rss_mb", "peak_rss_kb"])
        out.writerows([n, "", 2e6 * 6 / 1024] for (_, t), n in names.items() if t == 1)
    return tmp_path


def test_speed_is_per_megapixel_and_memory_per_pixel(tmp_path):
    (row,) = tables.speed(_write(tmp_path, {("mozjpeg-encode", 1): (0.5, 0.01)}))
    assert row["megapixels_per_second"] == pytest.approx(4.0)
    assert row["bytes_per_pixel"] == pytest.approx(6.0)
    assert row["spread_percent"] == pytest.approx(2.0)


def test_all_core_timings_of_older_runs_are_ignored(tmp_path):
    times = {("mozjpeg-encode", 1): (0.5, 0.01), ("mozjpeg-encode", 0): (0.1, 0.01)}
    (row,) = tables.speed(_write(tmp_path, times))
    assert row["megapixels_per_second"] == pytest.approx(4.0)


def test_a_healthy_run_has_no_findings(tmp_path):
    times = {
        ("null-cpp-encode", 1): (0.001, 0),
        ("libjpeg-turbo-encode", 1): (0.02, 0.0002),
        ("jpegli-encode", 1): (0.04, 0.0004),
        ("mozjpeg-encode", 1): (0.2, 0.002),
    }
    assert sanity.check(_write(tmp_path, times)) == []


@pytest.mark.parametrize(
    ("times", "expected"),
    [
        ({("jpegli-encode", 1): (0.9, 0), ("mozjpeg-encode", 1): (0.2, 0)}, "harness"),
        ({("mozjpeg-encode", 1): (0.2, 0.04)}, "at 20%"),
        ({("null-cpp-encode", 1): (0.1, 0), ("a-encode", 1): (0.2, 0)}, "nothing"),
        ({(c, 1): (t, 0) for c, t in (("a", 1), ("b", 1), ("c", 99))}, "c: 99 times"),
    ],
)
def test_each_problem_is_reported(tmp_path, times, expected):
    (finding,) = sanity.check(_write(tmp_path, times))
    assert expected in finding


def test_failures_are_reported(tmp_path):
    run = _write(tmp_path, {("a-encode", 1): (0.2, 0)}, failed=2)
    assert sanity.check(run) == ["2 of 3 quality measurements failed"]


def test_slow_codecs_are_repeated_less_but_never_once():
    def total(seconds):
        passes, warmup, flags = _repeats(seconds, 10)
        return (passes + warmup) * (int(flags[1]) + int(flags[3]))

    assert total(0.01) > 100
    assert total(182) == 2
    assert all(total(s) * s < 600 for s in (0.01, 0.2, 0.9, 5, 40, 180))
