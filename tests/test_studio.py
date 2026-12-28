"""The notebook. Skipped without its optional packages: ``uv sync --group notebook``."""

import sys
from types import SimpleNamespace

import pytest

from tests import sample_run

marimo = pytest.importorskip("marimo")


def test_shows_a_run_and_makes_a_report(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["studio"])
    import studio

    run = sample_run.write(tmp_path / "invented")
    given = {"runs": [], "picked": None, "refresh": SimpleNamespace(value=None)}
    given["opened"] = SimpleNamespace(value=str(run))
    _, found = studio.app.run(defs=given)
    assert found["study"].encoders
    for series in sample_run.STUDY.encoders:
        assert series.name in found["report"]
    assert "<svg" in found["report"] and "Unfinished" not in found["report"]
