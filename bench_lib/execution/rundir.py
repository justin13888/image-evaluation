"""A run directory. A run can be stopped and continued, split over machines, and
read while it goes on.

- ``study.json``: what is measured.
- ``manifest.json``: the machine, the code and the photos.
- ``plan.json``: what every process working on the run must have in common.
- ``rows/*.jsonl``: one line per measurement, written as soon as it is done.
- ``timing/``: ``times.jsonl`` and ``memory.jsonl``, one line per timed task."""

import hashlib
import json
import os
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from bench_lib.execution.task import Row, Task
from bench_lib.imageprep import file_digest

# Raised when newer code can no longer read what older code wrote.
CONTRACT = 1


def task_id(task: Task) -> str:
    """The same on every machine: no paths, only what is run on what."""
    key = [task.name, task.params, file_digest(task.input_path)]
    return hashlib.sha256(json.dumps(key, sort_keys=True).encode()).hexdigest()[:16]


def index_tasks(tasks: Iterable[Task]) -> dict[str, Task]:
    indexed: dict[str, Task] = {}
    for task in tasks:
        identifier = task_id(task)
        if identifier in indexed:
            raise RuntimeError(f"two measurements are both {task.name}")
        indexed[identifier] = task
    return indexed


def parse_shard(text: str) -> tuple[int, int]:
    """``2/8`` is the second of eight parts."""
    try:
        index, count = (int(part) for part in text.split("/"))
    except ValueError:
        raise ValueError(f"expected a shard like 2/8, got {text!r}") from None
    if not 1 <= index <= count:
        raise ValueError(f"shard {text} is outside 1..{count}")
    return index, count


def in_shard(task: Task, shard: tuple[int, int]) -> bool:
    """A unit stays together: whether a task is tried can depend on the ones before."""
    index, count = shard
    digest = hashlib.sha256(task.unit.encode()).hexdigest()
    return int(digest, 16) % count == index - 1


def read_lines(path: Path) -> list[dict[str, Any]]:
    """Without a line that a crash cut off; its measurement simply runs again."""
    found = []
    for line in path.read_text().splitlines() if path.exists() else ():
        try:
            found.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return found


def add_line(path: Path, line: Mapping[str, Any]) -> None:
    """The line break comes first, so that a line cut off by a crash stays alone."""
    with open(path, "a") as f:
        f.write("\n" + json.dumps(line))


class RunDir:
    def __init__(self, path: str | Path):
        self.path = Path(path)

    def agree_on_plan(self, plan: Mapping[str, Any]) -> None:
        """Record the plan, or check it against the one already recorded."""
        (self.path / "rows").mkdir(parents=True, exist_ok=True)
        target = self.path / "plan.json"
        text = json.dumps(plan, indent=2, sort_keys=True)
        part = self.path / f"plan.{os.uname().nodename}.{os.getpid()}.tmp"
        part.write_text(text)
        try:
            os.link(part, target)  # fails if another process was first
        except FileExistsError:
            recorded, now = json.loads(target.read_text()), json.loads(text)
            changed = [
                k for k in recorded.keys() | now.keys() if recorded.get(k) != now.get(k)
            ]
            if changed:
                raise RuntimeError(
                    f"{self.path} was started with a different "
                    f"{', '.join(sorted(changed))}; use a new directory"
                ) from None
        finally:
            part.unlink()

    def rows(self) -> list[Row]:
        """One per finished task, in the order of the study. A failure is replaced when
        the task is tried again."""
        found: dict[str, Any] = {}
        for path in sorted((self.path / "rows").glob("*.jsonl")):
            for row in read_lines(path):
                before = found.get(row["task_id"])
                if before is None or before["error"] or not row["error"]:
                    found[row["task_id"]] = row
        return sorted(found.values(), key=lambda row: row["index"])

    def progress(self) -> tuple[int, int]:
        """How many measurements of quality are done, and how many there are."""
        plan = self.path / "plan.json"
        total = json.loads(plan.read_text())["measurements"] if plan.exists() else 0
        return len(self.rows()), total

    def unfinished(self, tasks: Mapping[str, Task]) -> dict[str, Task]:
        """Failures are tried again. What took too long is not."""
        done = {r["task_id"] for r in self.rows() if r["slow"] or not r["error"]}
        return {i: task for i, task in tasks.items() if i not in done}

    def rows_file(self, shard: tuple[int, int]) -> Path:
        return self.path / "rows" / f"{shard[0]}-of-{shard[1]}.jsonl"

    def write(self, name: str, content: Mapping[str, Any]) -> None:
        path = self.path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(content, indent=2) + "\n")

    def manifest(self) -> dict[str, Any]:
        path = self.path / "manifest.json"
        if not path.exists():
            raise FileNotFoundError(f"{self.path} is not a run")
        manifest = json.loads(path.read_text())
        if manifest["contract"] != CONTRACT:
            raise ValueError(
                f"{self.path} was made by another version of this code; "
                f"look at it with commit {manifest['git'].get('commit')}"
            )
        return manifest
