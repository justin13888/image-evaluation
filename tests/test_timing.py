"""Timings must be per operation, and a failed one must never look like one."""

import stat

import fakes
import pytest

from bench_lib.execution import run, timing
from bench_lib.execution.rundir import read_lines
from bench_lib.execution.run import How
from bench_lib.execution.timing import repeats, time_tasks
from bench_lib.study.core import core

SLEEP_S = 0.05
SLEEPS = (
    f"time.sleep({SLEEP_S} * (int(option('--iterations')) + int(option('--warmup'))))"
)


def test_a_time_is_of_one_operation(tmp_path):
    task = fakes.task(fakes.codec(tmp_path, SLEEPS), fakes.photo(tmp_path))
    (line,) = time_tasks([task], {task.name: SLEEP_S}, tmp_path / "timing", most=10)
    # Whole-process time would be 12x; the wide bound tolerates a busy machine.
    assert line["passes"] == 12
    for seconds in [line["mean"], *line["times"]]:
        assert SLEEP_S <= seconds < 3 * SLEEP_S


def test_what_did_not_finish_is_listed_without_a_time(tmp_path):
    codec = fakes.codec(tmp_path, "")
    fine, slow = (fakes.task(codec, fakes.photo(tmp_path), name) for name in "ab")
    known, missing = time_tasks([fine, slow], {fine.name: 20}, tmp_path, most=1)
    assert "mean" in known and "mean" not in missing
    # Once it has succeeded, it is timed.
    _, now = time_tasks([fine, slow], {fine.name: 20, slow.name: 20}, tmp_path, most=1)
    assert "mean" in now


def test_memory_is_of_one_pass_and_a_failure_is_missing_not_zero(tmp_path):
    seen = tmp_path / "seen"
    works = fakes.codec(tmp_path, f"open({str(seen)!r}, 'a').write(str(sys.argv[1:]))")
    task = fakes.task(works, fakes.photo(tmp_path))
    assert (timing._peak_kb(task) or 0) > 1000
    assert "'--iterations', '1', '--warmup', '0'" in seen.read_text()
    broken = fakes.codec(tmp_path, "sys.exit(1)", "broken-encode")
    assert timing._peak_kb(fakes.task(broken, fakes.photo(tmp_path))) is None


def test_interrupted_timings_continue_where_they_stopped(tmp_path, monkeypatch):
    codec = fakes.codec(tmp_path, "")
    tasks = [fakes.task(codec, fakes.photo(tmp_path), f"q-{n}") for n in range(3)]
    seconds = {task.name: 20.0 for task in tasks}  # as if slow, so few repeats
    timed = []
    real = timing._hyperfine

    def stop_at_third(task, *rest):
        if len(timed) == 2:
            raise KeyboardInterrupt
        timed.append(task.name)
        return real(task, *rest)

    monkeypatch.setattr(timing, "_hyperfine", stop_at_third)
    with pytest.raises(KeyboardInterrupt):
        time_tasks(tasks, seconds, tmp_path, 10)
    with open(tmp_path / "times.jsonl", "a") as f:
        f.write('\n{"name": "cut o')

    timed.clear()
    lines = time_tasks(tasks, seconds, tmp_path, 10)
    assert timed == [tasks[2].name]
    assert [line["name"] for line in lines] == [task.name for task in tasks]
    assert time_tasks(tasks, seconds, tmp_path, 10) == lines
    assert timed == [tasks[2].name]


def test_memory_is_not_measured_twice_but_failures_are_tried_again(
    tmp_path, monkeypatch
):
    codec = fakes.codec(tmp_path, "")
    works, other = (fakes.task(codec, fakes.photo(tmp_path), name) for name in "ab")
    seconds = {works.name: 20, other.name: 20}
    asked = []

    def peak(task):
        asked.append(task.label)
        return 5000.0 if task is works or len(asked) > 2 else None

    monkeypatch.setattr(timing, "_peak_kb", peak)
    for _ in range(3):
        time_tasks([works, other], seconds, tmp_path, 1, memory=True)
    assert asked == ["a", "b", "b"]
    assert len(read_lines(tmp_path / "memory.jsonl")) == 3


def test_slow_codecs_are_repeated_less_but_never_once():
    def total(seconds):
        passes, warmup, flags = repeats(seconds, 10)
        return (passes + warmup) * (int(flags[1]) + int(flags[3]))

    assert total(0.01) > 100
    assert total(182) == 2
    assert all(total(s) * s < 600 for s in (0.01, 0.2, 0.9, 5, 40, 180))


def _put_hyperfine_on_path(tmp_path, monkeypatch, body):
    script = tmp_path / "hyperfine"
    script.write_text(f"#!/bin/sh\n{body}\n")
    script.chmod(script.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("PATH", str(tmp_path), prepend=":")


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ("echo hyperfine 1.20.0", "found: hyperfine 1.20.0"),
        ("echo hyperfine 20.0.0", "found: hyperfine 20.0.0"),
        ("echo no version is set >&2; exit 1", "no version is set"),
    ],
)
def test_an_unusable_hyperfine_is_refused(tmp_path, monkeypatch, body, message):
    _put_hyperfine_on_path(tmp_path, monkeypatch, body)
    with pytest.raises(RuntimeError, match=message) as error:
        time_tasks([], {}, tmp_path, 1)
    assert "mise install" in str(error.value)


def test_a_missing_hyperfine_is_refused(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(RuntimeError, match="found: none"):
        timing.require_hyperfine()


@pytest.mark.parametrize(
    ("timed", "shard", "refused"),
    [(True, "1/1", True), (False, "1/1", False), (True, "1/2", False)],
)
def test_a_run_that_times_checks_hyperfine_before_building(
    tmp_path, monkeypatch, timed, shard, refused
):
    class Built(Exception):
        pass

    def build(_codecs):
        raise Built

    _put_hyperfine_on_path(tmp_path, monkeypatch, "echo hyperfine 1.20.0")
    monkeypatch.setattr(run, "build", build)
    study = core() if timed else core().model_copy(update={"timing": None})
    with pytest.raises(RuntimeError if refused else Built):
        run.run_study(study, How(output=str(tmp_path / "run"), shard=shard))
