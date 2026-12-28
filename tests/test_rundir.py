"""Interrupted and split runs must end up with the same rows as a single one."""

import fakes
import pytest

from bench_lib.execution import run as running
from bench_lib.execution import workers
from bench_lib.execution.rundir import (
    CONTRACT,
    RunDir,
    add_line,
    in_shard,
    index_tasks,
    parse_shard,
)
from bench_lib.execution.run import How


@pytest.fixture
def tasks(tmp_path):
    codec = fakes.codec(tmp_path, "")
    made = []
    for n in range(40):
        source = fakes.photo(tmp_path, f"p{n}", bytes([n]))
        made += [fakes.task(codec, source, f"quality-{q}", unit=str(n)) for q in (1, 2)]
    return index_tasks(made)


def _run(run, tasks, shard=(1, 1), stop_after=None, **outcome):
    left = {i: t for i, t in run.unfinished(tasks).items() if in_shard(t, shard)}
    for done, identifier in enumerate(left):
        if done == stop_after:
            return
        index = list(tasks).index(identifier)
        row = {"task_id": identifier, "index": index, "error": None, "slow": False}
        add_line(run.rows_file(shard), row | outcome)


def _started(path, tasks):
    run = RunDir(path)
    run.agree_on_plan({"measurements": len(tasks)})
    return run


def test_shards_partition_the_work_and_merge_to_the_same_rows(tmp_path, tasks):
    whole, parts = (_started(tmp_path / name, tasks) for name in ("whole", "parts"))
    _run(whole, tasks)
    for n in (1, 2, 3):
        assert parts.unfinished(tasks)
        _run(parts, tasks, (n, 3))
    assert parts.rows() == whole.rows()
    assert parts.progress() == (len(tasks), len(tasks))
    sizes = [path.read_text().count("task_id") for path in parts.path.glob("rows/*")]
    assert sum(sizes) == len(tasks) and min(sizes) > 5


def test_a_unit_is_never_split(tasks):
    shards = {}
    for task in tasks.values():
        (mine,) = [n for n in (1, 2, 3) if in_shard(task, (n, 3))]
        assert shards.setdefault(task.unit, mine) == mine
    assert set(shards.values()) == {1, 2, 3}


def test_a_crash_loses_only_what_was_in_flight(tmp_path, tasks):
    run = _started(tmp_path / "run", tasks)
    _run(run, tasks, stop_after=10)
    with open(run.rows_file((1, 1)), "a") as f:
        f.write('\n{"task_id": "cut o')
    assert len(run.unfinished(tasks)) == len(tasks) - 10
    _run(run, tasks)
    assert not run.unfinished(tasks)


def test_failures_are_tried_again_but_slow_ones_are_not(tmp_path, tasks):
    run = _started(tmp_path / "run", tasks)
    _run(run, tasks, stop_after=5, error="took over 10 s", slow=True)
    _run(run, tasks, error="crashed")
    assert len(run.unfinished(tasks)) == len(tasks) - 5
    _run(run, tasks)
    assert not run.unfinished(tasks)
    assert sum(row["slow"] for row in run.rows()) == 5
    assert "crashed" not in {row["error"] for row in run.rows()}


def test_a_different_plan_is_refused(tmp_path):
    run = RunDir(tmp_path / "run")
    run.agree_on_plan({"commit": "a", "study": 1})
    run.agree_on_plan({"commit": "a", "study": 1})
    with pytest.raises(RuntimeError, match="different commit"):
        run.agree_on_plan({"commit": "b", "study": 1})


def test_a_run_of_another_version_is_refused(tmp_path):
    run = RunDir(tmp_path)
    with pytest.raises(FileNotFoundError, match="is not a run"):
        run.manifest()
    run.write("manifest.json", {"contract": CONTRACT + 1, "git": {"commit": "abc"}})
    with pytest.raises(ValueError, match="commit abc"):
        run.manifest()


def test_ids_follow_content_not_location(tmp_path):
    codec = fakes.codec(tmp_path, "")
    here = fakes.photo(tmp_path)
    (tmp_path / "elsewhere").mkdir()
    there = fakes.photo(tmp_path / "elsewhere")

    def ids(path):
        return index_tasks([fakes.task(codec, path)]).keys()

    assert ids(here) == ids(there)
    fakes.photo(tmp_path / "elsewhere", content=b"other")
    assert ids(here) != ids(there)


def test_two_tasks_that_are_the_same_are_refused(tmp_path):
    task = fakes.task(fakes.codec(tmp_path, ""), fakes.photo(tmp_path))
    with pytest.raises(RuntimeError, match="two measurements"):
        index_tasks([task, task])


@pytest.mark.parametrize("text", ["0/3", "4/3", "x", "1"])
def test_bad_shards_are_refused(text):
    with pytest.raises(ValueError):
        parse_shard(text)


def test_a_stopped_run_goes_on_where_it_was(tmp_path, monkeypatch):
    """With the real loop: the second start knows what was too slow in the first."""
    codec = fakes.codec(tmp_path, "")
    source = fakes.photo(tmp_path)
    first = fakes.task(codec, source, "quality-1")
    second = fakes.task(codec, source, "quality-2", easier=(first.name,))
    tasks = index_tasks([first, second])
    run = _started(tmp_path / "run", tasks)
    _run(run, tasks, stop_after=1, error="took over 10 s", slow=True)
    seen = {}

    def measure(todo, _limit, _jobs, _save, slow, *_):
        seen["todo"], seen["slow"] = [t.name for t in todo], slow

    monkeypatch.setattr(running, "measure", measure)
    running._measure(run, tasks, 10, 1, How(), None)
    assert seen == {"todo": [second.name], "slow": {first.name}}


def test_workers_are_limited_by_memory(monkeypatch):
    monkeypatch.setattr(workers, "get_physical_cores", lambda: 16)
    monkeypatch.setattr(workers, "_available_memory", lambda: 11 * 10**9)
    assert workers.resolve_jobs(None, 999, 2_800_000) == 11
    assert workers.resolve_jobs(None, 999, 61_000_000) == 1
    assert workers.resolve_jobs(4, 999, 61_000_000) == 4
