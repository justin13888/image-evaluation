import io

import pytest

from bench_lib.execution.build import rust_build_env
from bench_lib.toolchain import build_jobs, compiler


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, "cc"),
        ("", "cc"),
        ("clang", "clang"),
        ("sccache gcc", "gcc"),
        ("/usr/bin/ccache sccache gcc -m64", "gcc -m64"),
        ("sccache", "cc"),
    ],
)
def test_cache_launchers_are_dropped(monkeypatch, value, expected):
    monkeypatch.delenv("CC", raising=False)
    if value is not None:
        monkeypatch.setenv("CC", value)
    assert compiler("CC", "cc") == expected


def test_build_jobs_fit_in_free_memory(monkeypatch):
    def with_memory(gigabytes):
        text = f"MemTotal: 1 kB\nMemAvailable: {int(gigabytes * 1024**2)} kB\n"
        monkeypatch.setattr("builtins.open", lambda *_: io.StringIO(text))
        return build_jobs(2)

    monkeypatch.setattr("os.cpu_count", lambda: 16)
    assert with_memory(64) == 16
    assert with_memory(10) == 5
    assert with_memory(0.5) == 1


def test_c_code_inside_crates_gets_native_instructions(monkeypatch):
    monkeypatch.setenv("CFLAGS", "-g")
    monkeypatch.delenv("CXXFLAGS", raising=False)
    env = rust_build_env()
    assert env["CFLAGS"] == "-g -march=native"
    assert env["CXXFLAGS"] == "-march=native"
