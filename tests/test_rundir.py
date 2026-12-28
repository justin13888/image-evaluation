"""Interrupted and split runs must end up with the same rows as a single one."""

import json

import pytest

from bench_lib.catalog.registry import IMPLEMENTATIONS
from bench_lib.execution import workers
from bench_lib.execution.rundir import RunDir, in_shard, index_tasks, parse_shard
from bench_lib.execution.task import BenchmarkTask


@pytest.fixture
def tasks(tmp_path):
    made = []
    for n in range(40):
        image = tmp_path / f"image{n}.ppm"
        image.write_bytes(bytes([n]))
        made.append(
            BenchmarkTask(
                impl=IMPLEMENTATIONS[0],
                params={"quality": "80"},
                label="quality-80",
                input_path=str(image),
                source_path=str(image),
                iterations=1,
                warmup=0,
                threads=1,
                discard_output=False,
                measure_memory=False,
                pin_cores=False,
            )
        )
    return index_tasks(made)


def _run(run, tasks, shard=(1, 1), stop_after=None, error=None):
    todo = {i: t for i, t in run.unfinished(tasks).items() if in_shard(i, shard)}
    with run.writer(shard) as rows:
        for done, identifier in enumerate(todo):
            if done == stop_after:
                return
            row = {"task_id": identifier, "size": int(identifier, 16), "error": error}
            rows.write(json.dumps(row) + "\n")


def test_shards_partition_the_work_and_merge_to_the_same_rows(tmp_path, tasks):
    whole, parts = RunDir(tmp_path / "whole"), RunDir(tmp_path / "parts")
    for run in (whole, parts):
        run.agree_on_plan({"n": 1})
    _run(whole, tasks)
    for n in (1, 2, 3):
        assert parts.unfinished(tasks)
        _run(parts, tasks, (n, 3))
    assert not parts.unfinished(tasks)
    assert parts.rows() == whole.rows()
    sizes = [len(p.read_text().splitlines()) for p in parts.rows_dir.glob("*")]
    assert sum(sizes) == len(tasks) and min(sizes) > 5


def test_a_crash_loses_only_what_was_in_flight(tmp_path, tasks):
    run = RunDir(tmp_path / "run")
    run.agree_on_plan({"n": 1})
    _run(run, tasks, stop_after=10)
    with run.writer((1, 1)) as rows:
        rows.write('{"task_id": "cut o\n')
    assert len(run.unfinished(tasks)) == 30
    _run(run, tasks)
    assert not run.unfinished(tasks)


def test_failures_are_retried_and_never_hide_a_success(tmp_path, tasks):
    run = RunDir(tmp_path / "run")
    run.agree_on_plan({"n": 1})
    _run(run, tasks, error="timed out")
    assert len(run.unfinished(tasks)) == len(tasks)
    _run(run, tasks)
    assert not run.unfinished(tasks)


def test_a_different_plan_is_refused(tmp_path):
    run = RunDir(tmp_path / "run")
    run.agree_on_plan({"commit": "a", "sweep": 1})
    run.agree_on_plan({"commit": "a", "sweep": 1})
    with pytest.raises(RuntimeError, match="different commit"):
        run.agree_on_plan({"commit": "b", "sweep": 1})


def test_ids_follow_content_not_location(tmp_path, tasks):
    task = next(iter(tasks.values()))
    moved = tmp_path / "elsewhere" / "image0.ppm"
    moved.parent.mkdir()
    moved.write_bytes(b"\0")
    same = task.model_copy(update={"input_path": str(moved)})
    assert index_tasks([same]).keys() == index_tasks([task]).keys()
    moved.write_bytes(b"\7\7")
    assert index_tasks([same]).keys() != index_tasks([task]).keys()


@pytest.mark.parametrize("text", ["0/3", "4/3", "x", "1"])
def test_bad_shards_are_refused(text):
    with pytest.raises(ValueError):
        parse_shard(text)


def test_workers_are_limited_by_memory(monkeypatch):
    monkeypatch.setattr(workers, "get_physical_cores", lambda: 16)
    monkeypatch.setattr(workers, "_available_memory", lambda: 11 * 10**9)
    assert workers.resolve_jobs(None, 999, 2_800_000) == 11
    assert workers.resolve_jobs(None, 999, 61_000_000) == 1
    assert workers.resolve_jobs(4, 999, 61_000_000) == 4
