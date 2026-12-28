"""Whether this machine, right now, can produce numbers worth publishing."""

import json
import os
import platform
from pathlib import Path

from bench_lib.execution.system_info import get_git_info, get_timing_conditions

PASSED = "check-passed.json"


def record_pass(run: str | Path) -> None:
    """Note that a run had no findings, and where and from what code."""
    note = {"host": platform.node(), "commit": get_git_info()["commit"]}
    (Path(run) / PASSED).write_text(json.dumps(note))


def _check_passed(results: Path) -> bool:
    here = {"host": platform.node(), "commit": get_git_info()["commit"]}
    return any(json.loads(p.read_text()) == here for p in results.glob(f"*/{PASSED}"))


def problems(results: str | Path = "results") -> list[str]:
    """Why a canonical run must not start here; empty when it may."""
    now = get_timing_conditions()
    found = []
    if now["virtual_machine"]:
        found.append("this is a virtual machine, so other guests can disturb timings")
    if get_git_info().get("dirty"):
        found.append("the code has uncommitted changes; commit or stash them")
    if now["governors"] and now["governors"] != ["performance"]:
        found.append(
            f"the CPU governor is {', '.join(now['governors'])}; run "
            "`sudo cpupower frequency-set -g performance`"
        )
    busy = now["load_average_1m"]
    if busy > 0.1 * (os.cpu_count() or 1):
        found.append(f"the machine is busy (load {busy}); wait or close other programs")
    if not _check_passed(Path(results)):
        found.append(
            "no timing check passed here at this commit; run `mise run preflight`"
        )
    return found
