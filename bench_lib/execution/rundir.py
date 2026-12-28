"""A run directory that can be resumed, split across machines, and merged.

The list of measurements follows entirely from the command line, so every process
works it out for itself and agrees on it. ``plan.json`` pins that agreement: a
process whose options, code or codecs differ is refused. Each finished
measurement is appended to the process's own file at once, so a crash or a time
limit loses only what was in flight."""

import hashlib
import json
import os
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from bench_lib.execution.task import BenchmarkTask
from bench_lib.imageprep import file_digest


def task_id(task: BenchmarkTask) -> str:
    """Stable across machines: no paths, only what is run on what."""
    key = {
        "name": task.name(),
        "params": task.params,
        "input": file_digest(task.input_path),
    }
    return hashlib.sha256(json.dumps(key, sort_keys=True).encode()).hexdigest()[:16]


def parse_shard(text: str) -> tuple[int, int]:
    """``2/8`` is the second of eight parts."""
    try:
        index, count = (int(part) for part in text.split("/"))
    except ValueError:
        raise ValueError(f"expected a shard like 2/8, got {text!r}") from None
    if not 1 <= index <= count:
        raise ValueError(f"shard {text} is outside 1..{count}")
    return index, count


def in_shard(identifier: str, shard: tuple[int, int]) -> bool:
    """Ids are hashes, so slow codecs spread evenly over the parts."""
    index, count = shard
    return int(identifier, 16) % count == index - 1


class RunDir:
    def __init__(self, path: str):
        self.path = Path(path)
        self.rows_dir = self.path / "rows"

    def agree_on_plan(self, plan: Mapping[str, Any]) -> None:
        """Record the plan, or check it against the one already recorded."""
        self.rows_dir.mkdir(parents=True, exist_ok=True)
        target = self.path / "plan.json"
        text = json.dumps(plan, indent=2, sort_keys=True)
        tmp = self.path / f"plan.{os.uname().nodename}.{os.getpid()}.tmp"
        tmp.write_text(text)
        try:
            os.link(tmp, target)  # atomic, and fails if another process was first
        except FileExistsError:
            recorded = json.loads(target.read_text())
            now = json.loads(text)
            changed = [
                k for k in recorded.keys() | now.keys() if recorded.get(k) != now.get(k)
            ]
            if changed:
                raise RuntimeError(
                    f"{self.path} was started with a different "
                    f"{', '.join(sorted(changed))}; use a new directory"
                ) from None
        finally:
            tmp.unlink()

    def rows(self) -> dict[str, dict]:
        """The latest successful row per task, else its latest failure."""
        found: dict[str, dict] = {}
        for path in sorted(self.rows_dir.glob("*.jsonl")):
            for line in path.read_text().splitlines():
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    continue  # cut off by a crash; that task simply runs again
                previous = found.get(row["task_id"])
                if previous is None or previous["error"] or not row["error"]:
                    found[row["task_id"]] = row
        return found

    def unfinished(
        self, tasks: Mapping[str, BenchmarkTask]
    ) -> dict[str, BenchmarkTask]:
        rows = self.rows()
        return {i: t for i, t in tasks.items() if i not in rows or rows[i]["error"]}

    def writer(self, shard: tuple[int, int]):
        name = f"{shard[0]}-of-{shard[1]}.jsonl"
        return open(self.rows_dir / name, "a", buffering=1)


def index_tasks(tasks: Iterable[BenchmarkTask]) -> dict[str, BenchmarkTask]:
    indexed: dict[str, BenchmarkTask] = {}
    for task in tasks:
        identifier = task_id(task)
        if identifier in indexed:
            raise RuntimeError(f"two measurements are both {task.name()}")
        indexed[identifier] = task
    return indexed
