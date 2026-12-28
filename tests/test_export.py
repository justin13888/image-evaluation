"""What the site receives, from a run whose numbers are known."""

import json

import sample_run

from bench_lib.analysis import export


def test_a_run_is_exported_with_every_encoder(tmp_path):
    site = tmp_path / "site"
    export.write(sample_run.write(tmp_path / "run"), site)
    data = json.loads((site / "src" / "data" / "run.json").read_text())
    assert data["run"]["images"] == len(sample_run.PHOTOS)
    drawn = {point["encoder"] for point in data["rate_distortion"]}
    assert drawn == set(sample_run.LOSSY)
    checked = {row["encoder"]: row["identical"] for row in data["lossless_checks"]}
    assert checked == dict.fromkeys(sample_run.LOSSLESS, len(sample_run.PHOTOS))
    timed = {row["codec"] for row in data["speed"]}
    assert timed == set(sample_run.LOSSY) | set(sample_run.DECODERS)
