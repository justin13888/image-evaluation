"""How many tasks run at once, and on which cores."""

import os
import platform
import queue
import shutil
from dataclasses import dataclass
from typing import Dict, Optional

from bench_lib.execution.system_info import (
    fastest_core,
    get_physical_cores,
    physical_core_cpu_ids,
)

# Peak memory of one worker, measured with iqa-cli 1.2.1: scoring dominates.
_WORKER_BYTES_PER_PIXEL = 280


def _available_memory() -> Optional[int]:
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) * 1024
    except OSError:
        pass
    return None


def resolve_jobs(jobs: Optional[int], task_count: int, pixels: int = 0) -> int:
    """How many workers to run: ``jobs`` if given, else one per physical core, but
    never more than memory allows for images of this size. Swapping would slow
    every codec down by an amount that has nothing to do with the codec."""
    if jobs is not None:
        return max(1, min(jobs, task_count))
    workers = max(1, get_physical_cores() - 1)
    available = _available_memory()
    if available and pixels:
        fits = int(0.85 * available // (pixels * _WORKER_BYTES_PER_PIXEL))
        if fits < 1:
            need = pixels * _WORKER_BYTES_PER_PIXEL / 1e9
            print(
                f"Warning: scoring a {pixels / 1e6:.0f} MP image needs about "
                f"{need:.0f} GB, more than is free. Expect swapping."
            )
        workers = min(workers, max(1, fits))
    return max(1, min(workers, task_count))


@dataclass(frozen=True)
class AffinityPlan:
    pool: list[int]
    timing_core: int
    reserved: int


_affinity_warned = False


def affinity_plan(pin_cores: bool) -> Optional[AffinityPlan]:
    """The CPU-affinity plan when pinning is enabled and the platform supports it.

    ``pool`` is the physical cores minus core 0 (reserved for the OS/IO), one
    logical CPU id per physical core; the parallel pool pins one worker per pool
    core, and the rigorous single-threaded timing is fixed to ``timing_core`` (the
    last of the pool's fastest cores, away from CPU0's interrupt load). None when pinning is
    off, the platform lacks ``sched_setaffinity``/``taskset``, or there are too
    few cores to reserve one (a single warning is printed once per process)."""
    global _affinity_warned
    if not pin_cores:
        return None
    supported = (
        platform.system() == "Linux"
        and hasattr(os, "sched_setaffinity")
        and shutil.which("taskset") is not None
    )
    if not supported:
        if not _affinity_warned:
            print(
                "Note: CPU pinning requested but unavailable here (needs Linux + "
                "taskset); running unpinned — timing is less reproducible."
            )
            _affinity_warned = True
        return None
    ids = physical_core_cpu_ids()
    if len(ids) < 2:
        return None  # need one core to reserve plus at least one to work on
    pool = ids[1:]  # reserve core 0 for the OS/IO
    return AffinityPlan(pool, fastest_core(pool), ids[0])


# Each metric-pass worker thread pins itself (and thus every child harness it
# forks — encoder, reference decode, iqa-cli) to one dedicated core, so parallel
# tasks never migrate or share a core. The child inherits the forking thread's
# affinity on Linux, so no per-command taskset is needed for the quality pass.
def pin_worker(assign: "queue.Queue[int]") -> None:
    try:
        cpu = assign.get_nowait()
    except Exception:
        return
    try:
        os.sched_setaffinity(0, {cpu})
    except AttributeError, OSError:
        pass


def affinity_manifest(plan: Optional[AffinityPlan]) -> Dict[str, object]:
    """Reproducibility fields recording the CPU-pinning policy for a suite's
    manifest (None when unpinned). ``physical``/``logical`` are always recorded so
    a reader can see the machine the N-1 pool was sized against."""
    return {
        "pin_cores": plan is not None,
        "assigned_cores": plan.pool if plan else None,
        "reserved_core": plan.reserved if plan else None,
        "timing_core": plan.timing_core if plan else None,
        "physical_cores": get_physical_cores(),
        "logical_cores": os.cpu_count(),
    }
