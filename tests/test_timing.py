"""Timings must be per operation, and a failed measurement must never look like one."""

import csv
import json
import stat

import pytest

from bench_lib.catalog.registry import IMPLEMENTATIONS
from bench_lib.execution import run, timing
from bench_lib.execution.task import BenchmarkTask
from bench_lib.execution.timing import measure_memory, run_hyperfine_tasks
from bench_lib.study.options import RunArgs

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
    raw = run_hyperfine_tasks([task], str(tmp_path), ["-N", "--runs", "2"], False)
    result = json.load(open(raw))["results"][0]
    # Whole-process time would be 6x; the wide bound tolerates a busy machine.
    assert result["passes"] == 6
    for seconds in [result["mean"], *result["times"]]:
        assert SLEEP_S <= seconds < 3 * SLEEP_S


def _codec(tmp_path, name, body):
    task = _sleeping_task(tmp_path, iterations=4, warmup=2)
    script = tmp_path / name
    script.write_text(f"#!/bin/sh\n{body}\n")
    script.chmod(0o755)
    impl = task.impl.model_copy(update={"bin": str(script)})
    return task.model_copy(update={"impl": impl, "label": name})


def _peaks(tmp_path):
    with open(tmp_path / "memory.csv") as f:
        return [r["peak_rss_kb"] for r in csv.DictReader(f)]


def test_memory_is_of_one_pass_and_a_failure_is_missing_not_zero(tmp_path):
    seen = tmp_path / "seen"
    tasks = [
        _codec(tmp_path, "works", f'echo "$@" > {seen}'),
        _codec(tmp_path, "fails", "exit 1"),
    ]
    measure_memory(str(tmp_path), tasks)
    works, fails = _peaks(tmp_path)
    assert float(works) > 0
    assert fails == ""
    assert "--iterations 1 --warmup 0" in seen.read_text()


def test_interrupted_timings_continue_where_they_stopped(tmp_path, monkeypatch):
    task = _sleeping_task(tmp_path, iterations=1, warmup=0)
    tasks = [
        task.model_copy(update={"input_path": f"{n}.ppm", "source_path": f"{n}.ppm"})
        for n in range(3)
    ]
    seconds = {t.name(): 20.0 for t in tasks}  # treated as slow, so few repeats
    timed = []
    real = timing._run_hyperfine_chunk

    def crash_on_third(chunk, *rest):
        if len(timed) == 2:
            raise KeyboardInterrupt
        timed.append(chunk[0].name())
        return real(chunk, *rest)

    monkeypatch.setattr(timing, "_run_hyperfine_chunk", crash_on_third)
    with pytest.raises(KeyboardInterrupt):
        timing._time_by_cost(tasks, seconds, 10, str(tmp_path), False)
    with open(tmp_path / "times.jsonl", "a") as f:
        f.write('{"command": "cut o')

    timed.clear()
    monkeypatch.setattr(timing, "_run_hyperfine_chunk", real)
    raw = timing._time_by_cost(tasks, seconds, 10, str(tmp_path), False)
    results = json.load(open(raw))["results"]
    assert [r["command"] for r in results] == [t.name() for t in tasks]
    # A second start, after everything is done, measures nothing.
    monkeypatch.setattr(timing, "_run_hyperfine_chunk", crash_on_third)
    timed.extend(["x", "x"])
    assert timing._time_by_cost(tasks, seconds, 10, str(tmp_path), False) == raw


def test_memory_is_not_measured_twice_but_failures_are_retried(tmp_path):
    ran = tmp_path / "ran"
    works = _codec(tmp_path, "works", f"touch {ran}")
    measure_memory(str(tmp_path), [works, _codec(tmp_path, "other", "exit 1")])
    ran.unlink()
    measure_memory(str(tmp_path), [works, _codec(tmp_path, "other", "exit 0")])
    assert not ran.exists()
    assert all(float(peak) > 0 for peak in _peaks(tmp_path))


def _put_hyperfine_on_path(tmp_path, monkeypatch, body):
    script = tmp_path / "hyperfine"
    script.write_text(f"#!/bin/sh\n{body}\n")
    script.chmod(script.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("PATH", str(tmp_path), prepend=":")


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ("echo hyperfine 1.20.0", "hyperfine 2.x is needed, found 'hyperfine 1.20.0'"),
        ("echo hyperfine 20.0.0", "hyperfine 2.x is needed, found 'hyperfine 20.0.0'"),
        ("echo no version is set >&2; exit 1", "no version is set"),
    ],
)
def test_unusable_hyperfine_is_refused_before_timing(
    tmp_path, monkeypatch, capsys, body, message
):
    _put_hyperfine_on_path(tmp_path, monkeypatch, body)
    task = _sleeping_task(tmp_path, iterations=1, warmup=0)
    for time in (
        lambda: run_hyperfine_tasks([task], str(tmp_path), [], False),
        lambda: timing._time_by_cost([task], {task.name(): 1}, 1, str(tmp_path), False),
    ):
        with pytest.raises(SystemExit):
            time()
        out = capsys.readouterr().out
        assert message in out
        assert "mise install" in out


def test_missing_hyperfine_is_refused(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(SystemExit):
        timing.require_hyperfine()
    assert "'hyperfine' not found" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("options", "refused"),
    [
        ({"perf": "anchor"}, True),
        ({"perf": "off", "scaling": True}, True),
        ({"perf": "off"}, False),
        ({"perf": "anchor", "shard": "1/2"}, False),
    ],
)
def test_a_run_that_times_checks_hyperfine_before_building(
    tmp_path, monkeypatch, options, refused
):
    class Built(Exception):
        pass

    def build(_formats):
        raise Built

    _put_hyperfine_on_path(tmp_path, monkeypatch, "echo hyperfine 1.20.0")
    monkeypatch.setattr(run, "build_projects", build)
    with pytest.raises(SystemExit if refused else Built):
        run.run_sweep(RunArgs(output=str(tmp_path / "run"), **options))
