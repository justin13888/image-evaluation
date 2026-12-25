import pytest

from bench_lib.toolchain import compiler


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
