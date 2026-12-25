"""Timings must be per operation, and a failed measurement must never look like one."""

import csv
import json
import stat

from bench_lib.models import (
    IMPLEMENTATIONS,
    BenchmarkTask,
)
from bench_lib.runner import _run_hyperfine_tasks, measure_memory

SLEEP_S = 0.05


def _sleeping_task(tmp_path, iterations, warmup):
    """A task whose binary sleeps for a known time on every pass."""
    script = tmp_path / "fake-codec"
    script.write_text(
        "#!/bin/sh\n"
        'while [ $# -gt 0 ]; do case "$1" in\n'
        "--iterations) i=$2; shift;; --warmup) w=$2; shift;; esac; shift; done\n"
        f'sleep $(awk "BEGIN {{ print ($i + $w) * {SLEEP_S} }}")\n'
    )
    script.chmod(script.stat().st_mode | stat.S_IXUSR)
    impl = IMPLEMENTATIONS[0].model_copy(update={"bin": str(script)})
    return BenchmarkTask(
        impl=impl,
        params={},
        label="perf",
        input_path="image.ppm",
        source_path="image.ppm",
        iterations=iterations,
        warmup=warmup,
        threads=1,
        discard_output=True,
        measure_memory=False,
        pin_cores=False,
    )


def test_hyperfine_time_is_per_operation(tmp_path):
    task = _sleeping_task(tmp_path, iterations=4, warmup=2)
    raw = _run_hyperfine_tasks([task], str(tmp_path), ["-N", "--runs", "2"], False)
    result = json.load(open(raw))["results"][0]
    # Whole-process time would be 6x; the wide bound tolerates a busy machine.
    assert result["passes"] == 6
    for seconds in [result["mean"], *result["times"]]:
        assert SLEEP_S <= seconds < 3 * SLEEP_S


def test_failed_memory_measurement_is_missing_not_zero(tmp_path):
    measure_memory(str(tmp_path), ["false", "true"], ["fails", "works"])
    rows = {r["name"]: r for r in csv.DictReader(open(tmp_path / "memory.csv"))}
    assert rows["fails"]["peak_rss_kb"] == ""
    assert float(rows["works"]["peak_rss_kb"]) > 0
