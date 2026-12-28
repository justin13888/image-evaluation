"""Which C and C++ compilers to use. Standard library only: vendor/build_vendor.py
imports this before the Python environment exists."""

import os
import shlex

_LAUNCHERS = {"ccache", "sccache"}


def compiler(variable: str, default: str) -> str:
    """The compiler named by ``CC``/``CXX``, without any cache launcher.

    CMake reads ``CC="sccache gcc"`` as a compiler called sccache and fails its
    first check. The builds add their own launcher, so dropping it loses nothing."""
    words = shlex.split(os.environ.get(variable, ""))
    while words and os.path.basename(words[0]) in _LAUNCHERS:
        words.pop(0)
    return shlex.join(words) or default


def compiler_env() -> dict[str, str]:
    return {"CC": compiler("CC", "cc"), "CXX": compiler("CXX", "c++")}


def cpu_target() -> str:
    """The processor every codec is compiled for: this one, unless ``BENCH_CPU``
    names another. CI sets it so that builds can be reused between its machines.
    Nothing built that way may be timed."""
    return os.environ.get("BENCH_CPU") or "native"


def build_jobs(gigabytes_each: float) -> int:
    """How many build jobs fit in the memory that is free, up to one per core.

    Running out makes the system kill the build, or swap until it hardly moves."""
    cores = os.cpu_count() or 1
    try:
        with open("/proc/meminfo") as f:
            free_kb = next(
                int(line.split()[1]) for line in f if line.startswith("MemAvailable:")
            )
    except OSError, StopIteration:
        return cores
    return max(1, min(cores, int(free_kb / 1024**2 / gigabytes_each)))
