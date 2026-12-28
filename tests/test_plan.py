"""Which measurements a study leads to."""

import fakes
import pytest

from bench_lib.catalog.model import ImageFormat
from bench_lib.execution import plan
from bench_lib.execution.rundir import index_tasks
from bench_lib.study.core import core


@pytest.fixture
def photos(tmp_path):
    return [
        fakes.photo(tmp_path, f"p{n}", fakes.GREY[:-1] + bytes([n])) for n in (1, 2)
    ]


def test_only_the_usual_settings_and_the_ends_of_lossless_ones_are_timed(photos):
    series = core().encoders
    tasks = plan.encoder_tasks(series, photos)
    timed = {}
    for task in tasks:
        if task.timed:
            timed.setdefault(task.series, set()).add(task.label)
    assert timed["libwebp-encode"] == {"quality-75"}
    assert timed["libwebp-lossless-encode"] == {"method-0", "method-4", "method-6"}
    assert timed.keys() == {s.name for s in series}
    index_tasks(tasks)  # no two are the same


def test_a_harder_setting_waits_for_every_easier_one(photos):
    tasks = plan.encoder_tasks(core().only([ImageFormat.AVIF]).encoders, photos[:1])
    order = [task.name for task in tasks]
    by = {(t.series, t.label): t for t in tasks}
    slow = by["libavif-encode@speed-3", "quality-50"]
    assert set(slow.easier) == {
        by["libavif-encode@speed-3", "quality-40"].name,
        by["libavif-encode", "quality-50"].name,
    }
    assert by["libavif-encode@speed-9", "quality-10"].easier == ()
    for task in tasks:
        for name in task.easier:
            assert order.index(name) < order.index(task.name)
            easier = tasks[order.index(name)]
            assert easier.unit == task.unit  # or another machine might have it
    assert by["libavif-encode@tune-ssim", "quality-10"].unit != slow.unit


def test_decoders_are_given_only_what_they_accept(photos, monkeypatch, tmp_path):
    monkeypatch.setattr(
        plan,
        "encode_input",
        lambda made_by, point, photo: fakes.photo(
            tmp_path, f"{made_by.name}{point.label}"
        ),
    )
    study = core().only([ImageFormat.JPEG])
    unusual = next(i for i in study.inputs if i.needs)
    for given in study.inputs:
        tasks = plan._decoder_tasks(study, given, photos[:1])
        decoders = {task.codec.name for task in tasks}
        accepting = {
            name
            for name in study.decoders
            if unusual.needs in plan.CODECS[name].accepts
        }
        assert decoders == (accepting if given.needs else set(study.decoders))
        assert all(task.lossless == given.made_by.lossless for task in tasks)


def test_photos_for_timing_cover_small_and_large_ones(tmp_path):
    files = []
    for width in range(1, 12):
        header = f"P6\n{width} 1\n255\n".encode()
        files.append(fakes.photo(tmp_path, f"w{width:02}", header + bytes(3 * width)))
    picked = [files.index(f) + 1 for f in plan.spread(files, 3)]
    assert picked == [1, 6, 11]
    assert plan.spread(files, None) == files
    assert len(plan.spread(files, 1)) == 1


def test_a_study_builds_only_what_it_needs():
    names = {c.name for c in plan.codecs_of(core().only([ImageFormat.JXL]))}
    assert "libjxl-decode" in names  # scores every encoder
    assert "null-cpp-encode" in names
    assert not any("webp" in name or "avif" in name for name in names)
