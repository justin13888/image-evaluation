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
