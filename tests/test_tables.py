"""The published tables, checked against files whose sizes are known."""

import csv
import io
import json

import pytest

from bench_lib.analysis import tables


def _row(impl, image, step, scale=1.0, **changes):
    return {
        "impl": impl,
        "type": "encode",
        "format": "jpeg",
        "label": f"quality-{step}",
        "lossless": False,
        "error": None,
        "source_path": f"/x/{image}.ppm",
        "width": 100,
        "height": 100,
        "megapixels": 0.01,
        "filesize": int(1000 * scale * 2**step),
        "bpp": scale * 2**step,
        "ssimulacra2": 30.0 + 10 * step,
        "iw_ssim": 0.93 + 0.01 * step,
        "butteraugli": 1.0,
        "psnr": 40.0,
        **changes,
    }


def _run(scale, **changes):
    return [
        _row(impl, f"i{n}", step, s, **(changes if impl == "mozjpeg-encode" else {}))
        for impl, s in (("libjpeg-turbo-encode", 1.0), ("mozjpeg-encode", scale))
        for n in range(10)
        for step in range(7)
    ]


def test_a_known_saving_is_recovered():
    row, _ = tables.sizes(_run(0.8))
    assert row["ssimulacra2_percent"] == pytest.approx(-20)
    assert row["iw_ssim_percent"] == pytest.approx(-20)
    assert row["ssimulacra2_images"] == "10/10"
    assert row["verdict"] == "smaller"


def test_metrics_that_disagree_make_no_claim():
    rows = _run(0.8)
    for r in rows:
        if r["impl"] == "mozjpeg-encode":
            r["iw_ssim"] -= 0.01  # needs twice the bits by this metric
    row, _ = tables.sizes(rows)
    assert row["ssimulacra2_percent"] < 0 < row["iw_ssim_percent"]
    assert row["verdict"] == "no clear difference"


def test_failed_encodes_are_shown_but_never_compared():
    rows = _run(0.8)
    broken = _row("mozjpeg-encode", "i0", 3, ssimulacra2=-1.0, error="timed out")
    assert tables.sizes(rows + [broken]) == tables.sizes(rows)
    assert tables.results(rows + [broken])[-1]["error"] == "timed out"


def test_lossless_totals_use_only_images_everyone_finished():
    def row(impl, image, size, **changes):
        return _row(impl, image, 0, lossless=True, filesize=size, **changes)

    rows = [row("a", "i0", 100), row("a", "i1", 9999), row("b", "i0", 200)]
    rows.append(row("b", "i1", 0, error="crashed"))
    first, second = tables.lossless(rows)
    assert (first["encoder"], first["images"]) == ("a", "1/2")
    assert first["bpp"] * 2 == pytest.approx(second["bpp"])


def test_every_style_carries_the_same_values():
    table = tables.sizes(_run(0.8))
    assert json.loads(tables.render(table, "json")) == table
    read, _ = csv.DictReader(io.StringIO(tables.render(table, "csv")))
    assert float(read["ssimulacra2_percent"]) == table[0]["ssimulacra2_percent"]
    assert tables.render(table, "md").count("\n") == 3


def test_size_by_quality_is_flat_for_a_constant_saving():
    points = tables.by_quality(_run(0.8))
    assert [p["ssimulacra2"] for p in points] == list(tables.QUALITY_GRID)
    assert all(p["percent"] == pytest.approx(-20) for p in points)
    assert {p["images"] for p in points} == {"10/10"}


def test_size_by_quality_uses_the_same_images_everywhere():
    rows = [
        r
        for r in _run(0.8)
        if not (r["source_path"] == "/x/i0.ppm" and r["ssimulacra2"] > 70)
    ]
    assert {p["images"] for p in tables.by_quality(rows)} == {"9/10"}
