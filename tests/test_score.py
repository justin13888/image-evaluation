"""What is measured, and what happens when a codec is slow or broken."""

import threading
import time

import fakes
import numpy as np
import pytest

from bench_lib.catalog.model import ImageFormat
from bench_lib.execution import score

LIMIT_S = 1.0


@pytest.fixture(autouse=True)
def no_real_codecs(monkeypatch, tmp_path):
    """The reference decoder gives back a grey pixel, and iqa-cli fixed scores."""
    reference = fakes.codec(
        tmp_path,
        f"grey, planes = {fakes.GREY!r}, {planes(1, 1, 8, 444, [128] * 3)!r}\n"
        "open(option('--output'), 'wb').write(planes if 'planes' in params else grey)",
        "reference-decode",
    )
    monkeypatch.setattr(score, "CODECS", {reference.name: reference})
    monkeypatch.setattr(
        score, "REFERENCE_DECODERS", dict.fromkeys(ImageFormat, reference.name)
    )
    given = {"ssimulacra2": 99.0, "iw_ssim": 1.0, "butteraugli": 0.1, "psnr": 53.0}
    monkeypatch.setattr(score, "_scores", lambda *_: given)


def planes(width, height, depth, chroma, samples):
    return b"YCBCR %d %d %d %d\n" % (width, height, depth, chroma) + bytes(samples)


def measured(tasks, tmp_path, jobs=1, slow=None):
    rows = {}
    score.measure(
        tasks,
        LIMIT_S,
        jobs,
        lambda task, row: rows.__setitem__(task.name, row),
        set() if slow is None else slow,
    )
    return [rows[task.name] for task in tasks]


def test_an_encode_is_scored_against_the_photo(tmp_path):
    codec = fakes.codec(tmp_path, fakes.writes(b"12345"))
    (row,) = measured([fakes.task(codec, fakes.photo(tmp_path))], tmp_path)
    assert row["error"] is None
    assert (row["filesize"], row["bpp"]) == (5, 40)
    assert row["ssimulacra2"] == 99.0
    assert row["bit_exact"] is None  # nobody expects it of a lossy encoder


def test_a_lossless_encode_must_give_back_every_pixel(tmp_path):
    codec = fakes.codec(tmp_path, fakes.writes(b"12345"))
    same = fakes.photo(tmp_path)
    other = fakes.photo(tmp_path, "other", fakes.GREY[:-1] + b"\x70")
    tasks = [fakes.task(codec, path, lossless=True) for path in (same, other)]
    good, bad = measured(tasks, tmp_path)
    assert (good["bit_exact"], good["ssimulacra2"], good["psnr"]) == (True, 100, None)
    assert (bad["bit_exact"], bad["rgb_max_diff"]) == (False, 16)
    assert bad["bit_exact_diff_count"] == 1


SLOW_FROM_50 = "time.sleep(9 if int(params['quality']) >= 50 else 0)\n"


def _sweep(tmp_path, codec, name, easier=None):
    source = fakes.photo(tmp_path)
    tasks = []
    for quality in (10, 50, 90):
        before = [tasks[-1].name] if tasks else []
        before += [t.name for t in easier or () if t.label == f"quality-{quality}"]
        tasks.append(
            fakes.task(
                codec,
                source,
                f"quality-{quality}",
                params={"quality": str(quality)},
                easier=tuple(before),
                unit="one",
                series=name,
            )
        )
    return tasks


def test_after_a_slow_setting_harder_ones_are_not_tried(tmp_path):
    codec = fakes.codec(tmp_path, SLOW_FROM_50 + fakes.writes(b"1"))
    quick = fakes.codec(tmp_path, fakes.writes(b"1"), "quick-encode")
    usual = _sweep(tmp_path, codec, "usual")
    harder = _sweep(tmp_path, quick, "harder", easier=usual)
    rows = measured(usual + harder, tmp_path)
    skipped = "not run: an easier setting took over 1 s"
    assert [r["error"] for r in rows] == [
        *(None, "took over 1 s", skipped),
        *(None, skipped, skipped),
    ]
    assert [r["slow"] for r in rows] == [False, True, True] * 2
    # No number stands in for what was not measured.
    assert rows[1]["filesize"] is rows[1]["ssimulacra2"] is rows[1]["time_s"] is None


def test_a_codec_slowed_down_by_others_gets_the_machine_to_itself(tmp_path):
    source, seen = fakes.photo(tmp_path), tmp_path / "seen"
    # Slow the first time only, like a codec that shared the machine then.
    body = f"""
import pathlib
seen = pathlib.Path({str(seen)!r})
if not seen.exists():
    seen.touch()
    time.sleep(30)
{fakes.writes(fakes.GREY)}"""
    tasks = [fakes.task(fakes.codec(tmp_path, body), source)]
    (row,) = measured(tasks, tmp_path, jobs=2)
    assert not row["slow"] and row["filesize"]
    seen.unlink()
    (row,) = measured(tasks, tmp_path, jobs=1)
    assert row["slow"]


def test_nobody_else_works_while_one_has_the_machine_alone():
    machine, log = score.Machine(3), []

    def work(how, name):
        with how():
            log.append(f"{name} in")
            time.sleep(0.05)
            log.append(f"{name} out")

    ways = [machine.shared, machine.alone, machine.shared, machine.alone] * 3
    threads = [
        threading.Thread(target=work, args=(way, f"{way.__name__} {n}"))
        for n, way in enumerate(ways)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    for n, line in enumerate(log):
        if line.startswith("alone") and line.endswith("in"):
            assert log[n + 1] == line.replace("in", "out")


def test_what_was_slow_before_a_restart_still_counts(tmp_path):
    codec = fakes.codec(tmp_path, fakes.writes(b"1"))
    tasks = _sweep(tmp_path, codec, "usual")
    rows = measured(tasks[1:], tmp_path, slow={tasks[0].name})
    assert all(row["slow"] for row in rows)


def test_a_failure_says_why_and_does_not_stop_the_others(tmp_path):
    broken = fakes.codec(tmp_path, "sys.exit('no such colour')", "broken-encode")
    empty = fakes.codec(tmp_path, fakes.writes(b""), "empty-encode")
    fine = fakes.codec(tmp_path, fakes.writes(b"1"))
    source = fakes.photo(tmp_path)
    rows = measured([fakes.task(c, source) for c in (broken, empty, fine)], tmp_path, 3)
    assert "no such colour" in rows[0]["error"]
    assert "empty" in rows[1]["error"]
    assert rows[2]["error"] is None
    assert not any(row["slow"] for row in rows)


def _avif_decoder(tmp_path, rgb, ycbcr):
    codec = fakes.codec(
        tmp_path,
        f"data = {ycbcr!r} if 'planes' in params else {rgb!r}\n"
        "open(option('--output'), 'wb').write(data)",
        "avif-decode",
        ImageFormat.AVIF,
    )
    encoded = tmp_path / "in.avif"
    encoded.write_bytes(b"avif")
    source = fakes.photo(tmp_path)
    (row,) = measured([fakes.task(codec, source, input_path=str(encoded))], tmp_path)
    assert row["error"] is None
    return row


def test_an_avif_decoder_may_convert_to_rgb_in_its_own_way(tmp_path):
    rgb = b"P6\n1 1\n255\n\x80\x7f\x80"
    row = _avif_decoder(tmp_path, rgb, planes(1, 1, 8, 444, [128] * 3))
    assert (row["planes_exact"], row["planes_diff_count"]) == (True, 0)
    assert (row["bit_exact"], row["rgb_max_diff"]) == (False, 1)


def test_a_wrong_avif_plane_is_seen_even_if_the_rgb_is_the_same(tmp_path):
    ycbcr = planes(1, 1, 8, 444, [128, 128, 129])
    row = _avif_decoder(tmp_path, fakes.GREY, ycbcr)
    assert (row["planes_exact"], row["planes_diff_count"]) == (False, 1)
    assert row["bit_exact"] is True


def test_planes_are_compared_by_sample_and_shape(tmp_path):
    def compare(a, b):
        (tmp_path / "a").write_bytes(a)
        (tmp_path / "b").write_bytes(b)
        found = score._compare_planes(str(tmp_path / "a"), str(tmp_path / "b"))
        return found["planes_exact"], found.get("planes_diff_count")

    # 3x1 in 4:2:0: three luma samples, and two in each chroma plane.
    golden = planes(3, 1, 8, 420, [10, 11, 12, 1, 2, 3, 4])
    assert compare(golden, golden) == (True, 0)
    # A sample that is a newline does not end the header early.
    newline = planes(3, 1, 8, 420, [10] * 7)
    assert compare(newline, newline) == (True, 0)
    assert compare(golden, planes(3, 1, 8, 420, [10, 11, 12, 1, 9, 3, 5])) == (False, 2)
    # 10-bit samples take two bytes but count once.
    ten = planes(1, 1, 10, 400, [0x00, 0x01]), planes(1, 1, 10, 400, [0xFF, 0x02])
    assert compare(*ten) == (False, 1)
    # Same bytes, other shape.
    shapes = planes(2, 1, 8, 400, [1, 2]), planes(1, 2, 8, 400, [1, 2])
    assert compare(*shapes) == (False, None)
    with pytest.raises(RuntimeError, match="no YCbCr planes"):
        compare(golden, b"P6\n1 1\n255\nabc")
    with pytest.raises(RuntimeError, match="truncated"):
        compare(golden, golden[:-1])


def test_pictures_of_another_size_are_never_exact(tmp_path):
    wide = fakes.photo(tmp_path, "wide", b"P6\n2 1\n255\n" + bytes(6))
    assert score._compare_pixels(fakes.photo(tmp_path), wide) == {"bit_exact": False}
    assert score._pixels(wide).dtype == np.uint8
