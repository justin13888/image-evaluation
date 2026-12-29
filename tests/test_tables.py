"""The published tables, checked against files whose sizes are known."""

import csv
import io
import json

import pytest
import sample_run

from bench_lib.analysis import tables
from bench_lib.catalog.registry import CODECS


def _row(encoder, image, step, scale=1.0, **changes):
    codec = encoder if encoder in CODECS else "mozjpeg-encode"
    values = {
        "bpp": scale * 2**step,
        "ssimulacra2": 30.0 + 10 * step,
        "iw_ssim": 0.93 + 0.01 * step,
        "butteraugli": 5.0 - 0.5 * step,
        "psnr": 40.0,
    }
    return sample_run.row(encoder, codec, f"quality-{step}", image, **values | changes)


def _run(scale, **changes):
    return [
        _row(
            encoder,
            f"i{n}",
            step,
            s,
            **(changes if encoder == "mozjpeg-encode" else {}),
        )
        for encoder, s in (("libjpeg-turbo-encode", 1.0), ("mozjpeg-encode", scale))
        for n in range(10)
        for step in range(7)
    ]


def _at(rows, metric, score):
    (row,) = [
        r for r in tables.sizes(rows) if (r["metric"], r["score"]) == (metric, score)
    ]
    return row


def test_a_known_saving_is_recovered():
    for metric, score in (("ssimulacra2", 70), ("iw_ssim", 0.97)):
        row = _at(_run(0.8), metric, score)
        assert row["percent"] == pytest.approx(-20)
        assert row["images"] == "10/10"
        assert row["verdict"] == "smaller"
    # Nothing is extrapolated to a score that these encodes do not reach.
    assert _at(_run(0.8), "butteraugli", 1.0)["percent"] is None


def test_each_metric_is_read_at_its_own_score_and_speaks_for_itself():
    rows = _run(0.8)
    for r in rows:
        if r["series"] == "mozjpeg-encode":
            r["iw_ssim"] -= 0.005  # needs 1.4 times the bits by this metric
    assert _at(rows, "ssimulacra2", 70)["percent"] == pytest.approx(-20)
    assert _at(rows, "ssimulacra2", 70)["verdict"] == "smaller"
    # At exactly the same IW-SSIM, whatever SSIMULACRA2 says there.
    assert _at(rows, "iw_ssim", 0.97)["percent"] == pytest.approx(
        0.8 * 2**0.5 * 100 - 100, abs=0.5
    )
    assert _at(rows, "iw_ssim", 0.97)["verdict"] == "larger"


def test_lower_butteraugli_is_better():
    rows = _run(0.8)
    for r in rows:
        r["butteraugli"] -= 1.5
        if r["series"] == "mozjpeg-encode":
            r["butteraugli"] += 0.25  # further from the original at the same size
    row = _at(rows, "butteraugli", 1.0)
    assert row["percent"] == pytest.approx(0.8 * 2**0.5 * 100 - 100, abs=0.5)


def test_failed_encodes_are_shown_but_never_compared():
    rows = _run(0.8)
    broken = _row("mozjpeg-encode", "i0", 3, error="crashed")

    def shares(found):
        return [(r["metric"], r["score"], r["verdict"], r["percent"]) for r in found]

    assert shares(tables.sizes(rows + [broken])) == shares(tables.sizes(rows))
    assert tables.results(rows + [broken])[-1]["error"] == "crashed"


def test_only_settings_that_finished_every_photo_have_a_lossless_size():
    rows = [_lossless(name, i) for name in ("a", "b", "c") for i in ("i0", "i1")]
    rows[3] = _lossless("b", "i1", None, error="crashed")
    rows[5] = _lossless("c", "i1", None, error="took over 10 s", slow=True)
    found = {r["encoder"]: r for r in tables.lossless(rows)}
    assert {name: r["verdict"] for name, r in found.items()} == {
        "a": "identical",
        "b": "failed",
        "c": "over the time limit",
    }
    assert found["a"]["bpp"] == pytest.approx(8)
    assert found["b"]["bpp"] is found["c"]["bpp"] is None
    assert found["a"]["images"] == "2/2" and found["b"]["images"] == "1/2"


def test_an_encoder_that_was_too_slow_is_not_called_unclear():
    rows = _run(0.8)
    for r in rows:
        if r["series"] == "mozjpeg-encode" and r["ssimulacra2"] > 60:
            r |= {"error": "took over 10 s", "slow": True}
    # Where it finished, it is compared as usual.
    assert _at(rows, "ssimulacra2", 50)["verdict"] == "smaller"
    assert _at(rows, "ssimulacra2", 80)["verdict"] == "over the time limit"
    assert _at(rows, "ssimulacra2", 80)["over_limit"] == "30/70"


def test_an_unfinished_run_is_only_read_on_purpose(tmp_path):
    run = sample_run.write(tmp_path, _run(0.8), [])
    (run / "plan.json").write_text('{"measurements": 999}')
    with pytest.raises(ValueError, match="140 of 999"):
        tables.load(run)
    assert len(tables.load(run, unfinished=True)) == 140


def test_every_style_carries_the_same_values():
    table = tables.sizes(_run(0.8))
    assert json.loads(tables.render(table, "json")) == table
    read, *_ = csv.DictReader(io.StringIO(tables.render(table, "csv")))
    assert float(read["percent"]) == table[0]["percent"]
    assert tables.render(table, "md").count("\n") == 1 + len(table)


def test_rate_distortion_averages_only_settings_that_every_photo_finished():
    rows = _run(0.8)
    points = tables.rate_distortion(rows)
    images = {r["source_path"] for r in rows}
    mine = [p for p in points if p["encoder"] == "mozjpeg-encode"]
    everyone = [p for p in mine if p["photo"] == "all"]
    assert len(mine) == len(everyone) * (len(images) + 1)
    broken = next(r for r in rows if r["series"] == "mozjpeg-encode")
    broken["error"] = "crashed"
    left = tables.rate_distortion(rows)
    assert len([p for p in left if p["photo"] == "all"]) == (
        len([p for p in points if p["photo"] == "all"]) - 1
    )


def _timed(series, label, photo, **values):
    known = {"type": "encode", "series": series, "label": label, "megapixels": 2.0}
    return known | {"source_path": f"/x/{photo}.ppm"} | values


def test_points_carry_only_careful_times():
    rows = _run(0.8)
    timed = [
        _timed("mozjpeg-encode", "quality-3", "i0", mean=0.1),
        _timed("mozjpeg-encode", "quality-3", "i1", mean=0.3),
        _timed("mozjpeg-encode", "quality-4", "i0", mean=0.1),
        _timed("mozjpeg-encode", "quality-4", "i1"),  # did not finish
    ]
    found = {
        (p["photo"], p["setting"]): (p["ms_per_megapixel"], p["timed_images"])
        for p in tables.rate_distortion(rows, timed)
        if p["encoder"] == "mozjpeg-encode"
    }
    assert found["i0", "quality-3"] == (pytest.approx(50), "1/1")
    assert found["all", "quality-3"] == (pytest.approx(100), "2/10")
    assert found["all", "quality-4"] == (None, "0/10")
    # Never the rough time taken while scoring.
    assert found["i2", "quality-3"] == found["i0", "quality-2"] == (None, "0/1")


def _decoded(name, format, image="i0", **changes):
    known = {"type": "decode", "format": format, "bit_exact": True}
    return _row(name, image, 3, **known | {"rgb_max_diff": 0} | changes)


def test_decoders_are_judged_by_what_their_format_requires():
    differs = {"bit_exact": False, "rgb_max_diff": 1}
    rows = [
        _decoded("webp-bad", "webp", **differs),
        _decoded("jpeg-rounds", "jpeg", **differs),
        _decoded("jxl-bad", "jxl", lossless=True, **differs),
        _decoded("avif-own-rgb", "avif", planes_exact=True, **differs),
        _decoded("avif-bad", "avif", planes_exact=True),
        _decoded("avif-bad", "avif", "i1", planes_exact=False),
        _decoded("late", "png", error="took over 10 s", slow=True),
        _decoded("dead", "png", error="crashed"),
    ]
    found = {r["decoder"]: r for r in tables.decoders(rows)}
    assert {name: r["verdict"] for name, r in found.items()} == {
        "webp-bad": "wrong pixels",
        "jpeg-rounds": "differs, as the format allows",
        "jxl-bad": "wrong pixels",
        "avif-own-rgb": "exact",
        "avif-bad": "wrong pixels",
        "late": "over the time limit",
        "dead": "failed",
    }
    assert found["avif-own-rgb"]["largest_rgb_difference"] == 1


def _lossless(encoder, image, exact=True, **changes):
    return _row(encoder, image, 3, lossless=True, bit_exact=exact, **changes)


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
