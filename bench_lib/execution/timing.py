"""Careful timing with hyperfine, and peak memory. One codec at a time."""

import json
import math
import subprocess
import tempfile
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from typing import Any

from bench_lib.execution.rundir import add_line, read_lines
from bench_lib.execution.task import Task
from bench_lib.imageprep import REFERENCE_LIMIT_S, image_pixels


def require_hyperfine() -> None:
    """Every major version so far changed the layout of its JSON."""
    try:
        done = subprocess.run(
            ["hyperfine", "--version"], capture_output=True, text=True
        )
        found = done.stdout.strip() or done.stderr.strip()
    except FileNotFoundError:
        found = "none"
    if not found.startswith("hyperfine 2."):
        raise RuntimeError(
            f"hyperfine 2.x is needed, found: {found}. "
            "Run `mise install` for the version in mise.toml."
        )


def repeats(seconds: float, most: int) -> tuple[int, int, list[str]]:
    """Passes per process, warm-up passes, and hyperfine flags for one task.

    Starting a process takes a few milliseconds, so fast codecs need many passes to
    hide it. One that runs for seconds does not, and repeating it 150 times would take
    hours without a better answer."""
    passes = max(1, min(most, math.ceil(0.5 / max(seconds, 1e-3))))
    warmup = 2 if passes > 2 else 0
    if seconds < 1:
        return passes, warmup, ["--warmup", "1", "--runs", "10"]
    if seconds < 10:
        return passes, warmup, ["--warmup", "1", "--runs", "5"]
    # Two are the fewest that still show whether a timing is stable.
    return passes, warmup, ["--warmup", "0", "--runs", "3" if seconds < 60 else "2"]


def _hyperfine(task: Task, flags: list[str], limit_s: float | None = None) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        report = Path(folder) / "report.json"
        command = ["hyperfine", "--shell=none", *flags, "--export-json", str(report)]
        done = subprocess.run(
            [*command, task.shell()], capture_output=True, text=True, timeout=limit_s
        )
        if done.returncode:
            raise RuntimeError(f"timing {task.name} failed: {done.stderr.strip()}")
        (result,) = json.loads(report.read_text())["results"]
        return result


def _per_pass(result: dict, passes: int) -> dict[str, Any]:
    """Seconds for one pass. hyperfine times the process, which runs the codec
    ``passes`` times. Its start, and reading the input once, stay in; the null codecs
    show how much that is."""
    summary = result["summary"]
    wall = summary["time_wall_clock"]
    seconds = {k: wall.get(k) for k in ("mean", "stddev", "median", "min", "max")}
    seconds |= {k: summary[f"time_{k}"]["mean"] for k in ("user", "system")}
    return {
        **{k: None if v is None else v / passes for k, v in seconds.items()},
        "times": [
            m["time_wall_clock"]["value"] / passes for m in result["measurements"]
        ],
        "passes": passes,
    }


def about(task: Task) -> dict[str, Any]:
    """What a line of ``times.jsonl`` says about what was timed."""
    return {
        "name": task.name,
        "series": task.series,
        "role": task.role,
        "codec": task.codec.name,
        "format": task.codec.format,
        "type": task.codec.operation,
        "label": task.label,
        "source_path": task.source_path,
        "megapixels": image_pixels(task.source_path) / 1e6,
    }


def _peak_kb(task: Task) -> float | None:
    """Of the process, running the codec once: repeating it in one process can raise
    the peak by a third."""
    try:
        once = replace(task, passes=1, warmup=0, core=None)
        result = _hyperfine(once, ["--runs", "1"], REFERENCE_LIMIT_S)
        return result["summary"]["memory_peak_resident"]["max"] / 1024
    except (subprocess.SubprocessError, RuntimeError, OSError) as error:
        print(f"  no memory figure for {task.name}: {error}")
        return None


def time_tasks(
    tasks: list[Task],
    seconds: Mapping[str, float],
    folder: Path,
    most: int,
    core: int | None = None,
    memory: bool = False,
) -> list[dict[str, Any]]:
    """Time each task, saving it at once so an interrupted run can continue.

    ``seconds`` is roughly how long each takes; one without is listed as missing. The
    slowest come last, so stopping early loses the least."""
    require_hyperfine()
    folder.mkdir(parents=True, exist_ok=True)
    saved = folder / "times.jsonl"
    done = {line["name"]: line for line in read_lines(saved)}
    # One that was missing may have succeeded since.
    left = [
        task
        for task in tasks
        if task.name not in done
        or (task.name in seconds and "mean" not in done[task.name])
    ]
    left.sort(key=lambda task: seconds.get(task.name, 0))
    print(f"{len(tasks) - len(left)} of {len(tasks)} timings are already done")
    for n, task in enumerate(left, start=1):
        line = about(task)
        if task.name in seconds:
            passes, warmup, flags = repeats(seconds[task.name], most)
            repeated = replace(task, passes=passes, warmup=warmup, core=core)
            line |= _per_pass(_hyperfine(repeated, flags), passes + warmup)
            print(f"[{n}/{len(left)}] {task.name}: {line['mean']:.4g} s", flush=True)
        done[task.name] = line
        add_line(saved, line)
    if memory:
        path = folder / "memory.jsonl"
        known = {m["name"] for m in read_lines(path) if m["peak_rss_kb"]}
        print("Measuring peak memory", flush=True)
        for task in tasks:
            if task.name in seconds and task.name not in known:
                add_line(path, {"name": task.name, "peak_rss_kb": _peak_kb(task)})
    return [done[task.name] for task in tasks]
