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
        "butteraugli": 5.0 - 0.5 * step,
        "psnr": 40.0,
        "bit_exact": None,
        **changes,
    }


def _run(scale, **changes):
    return [
        _row(impl, f"i{n}", step, s, **(changes if impl == "mozjpeg-encode" else {}))
        for impl, s in (("libjpeg-turbo-encode", 1.0), ("mozjpeg-encode", scale))
        for n in range(10)
        for step in range(7)
    ]


def _web(rows):
    (row,) = [r for r in tables.sizes(rows) if r["band"] == "high to very high"]
    return row


def test_a_known_saving_is_recovered():
    row = _web(_run(0.8))
    assert row["ssimulacra2_percent"] == pytest.approx(-20)
    assert row["iw_ssim_percent"] == pytest.approx(-20)
    assert row["ssimulacra2_images"] == "10/10"
    assert row["verdict"] == "smaller"


def test_metrics_that_disagree_make_no_claim():
    rows = _run(0.8)
    for r in rows:
        if r["impl"] == "mozjpeg-encode":
            r["iw_ssim"] -= 0.005  # needs 1.4 times the bits by this metric
    row = _web(rows)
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
    read, *_ = csv.DictReader(io.StringIO(tables.render(table, "csv")))
    assert float(read["ssimulacra2_percent"]) == table[0]["ssimulacra2_percent"]
    assert tables.render(table, "md").count("\n") == 1 + len(tables.BANDS)


def test_butteraugli_must_agree_near_the_top_and_is_silent_below():
    rows = _run(0.8)
    for r in rows:
        if r["impl"] == "mozjpeg-encode":
            r["butteraugli"] += 0.2  # needs 1.3 times the bits by this metric
    verdicts = {r["band"]: r["verdict"] for r in tables.sizes(rows)}
    assert verdicts.pop("very high to excellent") == "no clear difference"
    assert set(verdicts.values()) == {"smaller"}
    assert _web(rows)["butteraugli_images"] is None


def test_a_speed_setting_stands_in_for_an_encoder_that_was_not_run():
    rows = _run(0.8)
    for r in rows:
        if r["impl"] == "mozjpeg-encode":
            r["impl"] = "libavif-encode@speed-8"
    assert _web(rows)["series"] == "main"


def test_rate_distortion_averages_only_settings_that_every_photo_finished():
    rows = _run(0.8)
    points = tables.rate_distortion(rows)
    images = {r["source_path"] for r in rows}
    mine = [p for p in points if p["encoder"] == "mozjpeg-encode"]
    everyone = [p for p in mine if p["photo"] == "all"]
    assert len(mine) == len(everyone) * (len(images) + 1)
    broken = next(r for r in rows if r["impl"] == "mozjpeg-encode")
    broken["error"] = "crashed"
    left = tables.rate_distortion(rows)
    assert len([p for p in left if p["photo"] == "all"]) == (
        len([p for p in points if p["photo"] == "all"]) - 1
    )


def test_the_quality_ranges_leave_no_gap():
    limits = list(tables.BANDS.values())
    assert all(low[1] == high[0] for low, high in zip(limits, limits[1:]))


def _decoded(impl, fmt, image="i0", **changes):
    return _row(impl, image, 3) | {
        "type": "decode",
        "format": fmt,
        "metric_basis": "golden",
        "bit_exact": True,
        "rgb_max_diff": 0,
        "planes_exact": None,
        **changes,
    }


def test_decoders_are_judged_by_what_their_format_requires():
    differs = {"bit_exact": False, "rgb_max_diff": 1}
    rows = [
        _decoded("webp-bad", "webp", **differs),
        _decoded("jpeg-rounds", "jpeg", **differs),
        _decoded("jxl-bad", "jxl", metric_basis="source", **differs),
        _decoded("avif-own-rgb", "avif", planes_exact=True, **differs),
        _decoded("avif-bad", "avif", planes_exact=True),
        _decoded("avif-bad", "avif", "i1", planes_exact=False),
        _decoded("avif-old-run", "avif", **differs),
        _decoded("dead", "png", error="crashed", bit_exact=None),
    ]
    found = {r["decoder"]: r for r in tables.decoders(rows)}
    assert {name: r["verdict"] for name, r in found.items()} == {
        "webp-bad": "wrong pixels",
        "jpeg-rounds": "differs, as the format allows",
        "jxl-bad": "wrong pixels",
        "avif-own-rgb": "exact",
        "avif-bad": "wrong pixels",
        "avif-old-run": "not checked",
        "dead": "failed",
    }
    assert found["avif-own-rgb"]["largest_rgb_difference"] == 1


def _lossless(impl, image, exact=True, **changes):
    return _row(impl, image, 3, lossless=True, bit_exact=exact, **changes)


def test_lossless_files_that_changed_or_failed_are_called_out():
    rows = [_lossless(e, i) for e in ("good", "bad", "dead") for i in ("i0", "i1")]
    rows[2] |= {"bit_exact": False}
    for r in rows[4:]:
        r |= {"bit_exact": None, "error": "crashed"}
    verdicts = {r["encoder"]: r["verdict"] for r in tables.lossless(rows)}
    assert verdicts == {"good": "identical", "bad": "pixels changed", "dead": "failed"}
    good = next(r for r in tables.lossless(rows) if r["encoder"] == "good")
    assert good["images"] == "2/2"  # one that never works does not shrink the rest
    checks = {r["encoder"]: r for r in tables.lossless_checks(rows)}
    assert checks["bad"]["identical"] == checks["bad"]["pixels_changed"] == 1
    assert checks["dead"]["failed"] == checks["dead"]["files"] == 2


def test_size_by_quality_is_flat_for_a_constant_saving():
    points = tables.by_quality(_run(0.8))
    # The made-up encodes score from 30 to 90.
    assert [p["ssimulacra2"] for p in points] == list(range(30, 91, 2))
    assert all(p["percent"] == pytest.approx(-20) for p in points)
    assert {p["images"] for p in points} == {"10/10"}


def test_size_by_quality_uses_the_same_images_everywhere():
    rows = [
        r
        for r in _run(0.8)
        if not (r["source_path"] == "/x/i0.ppm" and r["ssimulacra2"] > 70)
    ]
    assert {p["images"] for p in tables.by_quality(rows)} == {"9/10"}
