"""A changed codec source must always be rebuilt, never silently reused."""

import importlib.util
import os
import subprocess
from pathlib import Path
from typing import Any

import pytest

SCRIPT = Path(__file__).parent.parent / "vendor" / "build_vendor.py"


def _git(path, *args):
    identity = ["-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    options = ["-c", "commit.gpgsign=false", "-c", "protocol.file.allow=always"]
    subprocess.run(
        ["git", "-C", str(path), *identity, *options, "-c", "core.hooksPath=", *args],
        check=True,
        capture_output=True,
    )


def _commit(path, text):
    (path / "codec.c").write_text(text)
    _git(path, "add", "-A")
    _git(path, "commit", "-m", text)


@pytest.fixture
def vendor(tmp_path, monkeypatch):
    # A git hook exports GIT_DIR; without this, _git would act on the repository
    # being pushed instead of the ones made here.
    for name in [name for name in os.environ if name.startswith("GIT_")]:
        monkeypatch.delenv(name)
    spec = importlib.util.spec_from_file_location("build_vendor", SCRIPT)
    assert spec and spec.loader
    module: Any = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "VENDOR_DIR", str(tmp_path))
    monkeypatch.setattr(module, "BUILD_DIR", str(tmp_path / "build"))
    monkeypatch.setattr(module, "STAMP_DIR", str(tmp_path / "install" / "stamps"))
    for source in ("zlib", "libpng", "mimalloc"):
        (tmp_path / source).mkdir()
        _git(tmp_path / source, "init")
        _commit(tmp_path / source, "one")
    module.built = []
    for source in ("zlib", "libpng", "mimalloc"):
        monkeypatch.setattr(
            module, f"build_{source}", _recorder(module.built, source), raising=True
        )
    return module


def _recorder(built, name):
    def build():
        built.append(name)

    return build


def _build(module, *targets):
    module.built.clear()
    module.main(list(targets))
    return module.built[:]


def test_rebuilds_only_what_changed_and_what_depends_on_it(vendor, tmp_path):
    everything = ["zlib", "mimalloc", "libpng"]
    assert _build(vendor, *everything) == everything
    assert _build(vendor, *everything) == []

    _commit(tmp_path / "zlib", "two")
    assert _build(vendor, *everything) == ["zlib", "libpng"]


def test_local_edit_and_flag_change_force_a_rebuild(vendor, tmp_path, monkeypatch):
    _build(vendor, "mimalloc")
    (tmp_path / "mimalloc" / "codec.c").write_text("patched")
    assert _build(vendor, "mimalloc") == ["mimalloc"]
    monkeypatch.setattr(vendor, "OPT_FLAGS", ["-O2"])
    assert _build(vendor, "mimalloc") == ["mimalloc"]


def test_failed_build_is_retried(vendor, monkeypatch):
    def fail():
        raise RuntimeError("compiler error")

    good = vendor.build_zlib
    _build(vendor, "zlib")
    monkeypatch.setattr(vendor, "OPT_FLAGS", ["-O2"])
    monkeypatch.setattr(vendor, "build_zlib", fail)
    with pytest.raises(RuntimeError):
        _build(vendor, "zlib")
    monkeypatch.setattr(vendor, "build_zlib", good)
    assert _build(vendor, "zlib") == ["zlib"]


def test_drifted_nested_submodule_is_refused(vendor, tmp_path):
    outer = tmp_path / "zlib"
    _git(outer, "submodule", "add", str(tmp_path / "mimalloc"), "nested")
    _git(outer, "commit", "-m", "add nested")
    _build(vendor, "zlib")
    _commit(outer / "nested", "newer")
    with pytest.raises(RuntimeError, match="nested"):
        _build(vendor, "zlib")


def test_missing_nested_submodules_are_explained(vendor, tmp_path):
    outer = tmp_path / "zlib"
    _git(outer, "submodule", "add", str(tmp_path / "mimalloc"), "nested")
    _git(outer, "commit", "-m", "add nested")
    _git(outer, "submodule", "deinit", "-f", "nested")
    with pytest.raises(RuntimeError, match="not checked out"):
        _build(vendor, "zlib")


def test_works_inside_a_git_hook(vendor, tmp_path, monkeypatch):
    """Git points hooks at the outer repository through the environment."""
    monkeypatch.setenv("GIT_DIR", str(tmp_path / "libpng" / ".git"))
    monkeypatch.setenv("GIT_INDEX_FILE", str(tmp_path / "elsewhere"))
    assert _build(vendor, "zlib") == ["zlib"]
