"""A whole run, from a study to a finished run directory."""

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from bench_lib.datasets import registry
from bench_lib.execution import effort, scaling
from bench_lib.execution.build import build, check_built, install_iqa_cli
from bench_lib.execution.manifest import manifest
from bench_lib.execution.plan import codecs_of, null_tasks, plan, spread
from bench_lib.execution.rundir import (
    RunDir,
    add_line,
    in_shard,
    index_tasks,
    parse_shard,
)
from bench_lib.execution.score import measure, probe
from bench_lib.execution.system_info import (
    get_git_info,
    get_system_info,
    get_timing_conditions,
)
from bench_lib.execution.task import Row, Task
from bench_lib.execution.timing import require_hyperfine, time_tasks
from bench_lib.execution.workers import AffinityPlan, affinity_plan, resolve_jobs
from bench_lib.imageprep import file_digest, image_pixels
from bench_lib.study.model import Study
from bench_lib.toolchain import cpu_target


@dataclass(frozen=True)
class How:
    """What does not change a result: where it goes and how the work is done."""

    # Continues a run that is already there.
    output: str | None = None
    # At once, for quality and size. None: as many as fit.
    jobs: int | None = None
    shard: str = "1/1"
    skip_build: bool = False
    keep_files: bool = False
    pin_cores: bool = True


def _agreement(study: Study, tasks: Mapping[str, Task]) -> dict[str, object]:
    """What every process working on one run must have in common."""
    programs = {codec.program for codec in codecs_of(study)}
    return {
        "measurements": len(tasks),
        "tasks": hashlib.sha256("".join(sorted(tasks)).encode()).hexdigest(),
        "study": hashlib.sha256(study.model_dump_json().encode()).hexdigest(),
        "commit": get_git_info().get("commit"),
        "programs": {program: file_digest(program) for program in sorted(programs)},
        "cpu": get_system_info()["cpu"],
    }


def _measure(
    run: RunDir,
    tasks: Mapping[str, Task],
    limit_s: float,
    jobs: int,
    how: How,
    cores: AffinityPlan | None,
) -> None:
    """Everything of this shard that has no result yet."""
    shard = parse_shard(how.shard)
    left = {i: t for i, t in run.unfinished(tasks).items() if in_shard(t, shard)}
    ids = {task.name: identifier for identifier, task in left.items()}
    positions = {identifier: n for n, identifier in enumerate(tasks)}
    slow = {tasks[r["task_id"]].name for r in run.rows() if r["slow"]}
    print(f"{len(tasks)} measurements, {len(left)} left to do here", flush=True)
    path = run.rows_file(shard)

    def save(task: Task, row: Row) -> None:
        identifier = ids[task.name]
        add_line(path, {**row, "task_id": identifier, "index": positions[identifier]})

    if left:
        pool = cores.pool if cores else None
        todo = list(left.values())
        measure(todo, limit_s, jobs, save, slow, pool, how.keep_files)


def _time(
    study: Study, run: RunDir, planned: Mapping[str, Task], cores: AffinityPlan | None
) -> None:
    assert study.timing
    tasks = [task for task in planned.values() if task.timed]
    photos = spread(sorted({t.source_path for t in tasks}), study.timing.photos)
    tasks = [task for task in tasks if task.source_path in photos]
    seconds = {
        planned[row["task_id"]].name: row["time_s"]
        for row in run.rows()
        if row["time_s"] is not None
    }
    nulls = null_tasks(study, photos)
    seconds |= {task.name: probe(task, study.limit_s) for task in nulls}
    # The machine may be busier than when the run began, or another one.
    run.write("timing/conditions.json", get_timing_conditions())
    time_tasks(
        [*nulls, *tasks],
        seconds,
        run.path / "timing",
        study.timing.passes,
        cores.timing_core if cores else None,
        study.timing.memory,
    )


def new_directory() -> str:
    return f"results/{datetime.now():%Y%m%d-%H%M%S}"


def run_study(study: Study, how: How) -> Path:
    """Measure everything in ``study`` that the run directory does not have yet."""
    shard = parse_shard(how.shard)
    split = shard[1] > 1
    if split and not how.output:
        raise ValueError("--shard needs --output, so that all parts share a directory")
    if cpu_target() != "native":
        raise ValueError("BENCH_CPU is set: codecs must be built for this machine")
    if not split and (study.timing or study.scaling):
        require_hyperfine()  # before hours of other work, not after
    codecs = codecs_of(study)
    if not how.skip_build:
        build(codecs)
        install_iqa_cli()
    check_built(codecs)

    run = RunDir(how.output or new_directory())
    tasks = index_tasks(plan(study))
    run.agree_on_plan(_agreement(study, tasks))
    study.save(run.path / "study.json")
    cores = affinity_plan(how.pin_cores)
    largest = max((image_pixels(t.source_path) for t in tasks.values()), default=0)
    jobs = resolve_jobs(how.jobs, len(tasks), largest)
    if not (run.path / "manifest.json").exists():
        run.write("manifest.json", manifest(study, jobs, cores))
    print(f"Results go to {run.path}", flush=True)

    _measure(run, tasks, study.limit_s, jobs, how, cores)
    if split:
        done, total = run.progress()
        print(f"This part is done, and {done} of {total} measurements of the run.")
        # Timing needs a machine to itself.
        print("When all are, run this again without --shard to finish.")
        return run.path
    if study.timing:
        _time(study, run, tasks, cores)
    sources = registry.files(study.dataset, sample=study.photos)
    if study.scaling:
        core = cores.timing_core if cores else None
        scaling.run_scaling(study, sources, run.path / "scaling", core)
    if study.effort:
        part = RunDir(run.path / "effort")
        extra = index_tasks(effort.effort_tasks(study.effort, sources))
        part.agree_on_plan({"measurements": len(extra)})
        _measure(part, extra, study.limit_s, jobs, how, cores)
        effort.report(part.path, part.rows())
    failed = [r for r in run.rows() if r["error"] and not r["slow"]]
    print(f"\nDone, with {len(failed)} failures. ./bench table {run.path} shows it.")
    for row in failed:
        print(f"  ✗ {row['series']} {row['label']}: {row['error']}")
    return run.path
