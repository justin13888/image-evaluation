"""The study format, and the core study."""

import json

import pytest
from pydantic import ValidationError

from bench_lib.catalog.model import ImageFormat, Operation
from bench_lib.catalog.registry import CODECS, PROJECTS
from bench_lib.catalog.settings import LibjxlEncode, LibwebpEncode
from bench_lib.study.core import core, core_effort
from bench_lib.study.model import CONTRACT, Inputs, Series, Study

WEBP = Series(
    name="webp",
    settings=LibwebpEncode(quality=75.0, method=4),
    axis="quality",
    values=(10.0, 50.0, 75.0, 90.0),
)


def test_a_saved_study_is_the_same_study(tmp_path):
    study = core().model_copy(update={"effort": core_effort()})
    study.save(tmp_path / "study.json")
    assert Study.load(tmp_path / "study.json") == study


def test_a_study_of_another_version_is_refused(tmp_path):
    path = tmp_path / "study.json"
    core().save(path)
    path.write_text(json.dumps(json.loads(path.read_text()) | {"contract": 0}))
    with pytest.raises(ValidationError, match="contract"):
        Study.load(path)
    assert CONTRACT == 1


def test_every_codec_is_in_the_core_study():
    study = core()
    encoders = {s.settings.codec for s in study.encoders}
    scoring = {s.scored_by for s in study.encoders}
    for codec in CODECS.values():
        if codec.format is None or codec.name in scoring:
            continue
        measured = encoders if codec.operation == Operation.ENCODE else study.decoders
        assert codec.name in measured


def test_advice_of_authors_is_measured():
    advised = {
        (str(s.settings.codec), s.lossless): s
        for s in core().encoders
        if s.role == "recommended"
    }
    for project in PROJECTS.values():
        for advice in project.recommended:
            series = advised[advice.encoder, advice.lossless]
            assert advice.settings.items() <= series.settings.given().items()
            assert series.source == advice.source


def test_points_run_from_easy_to_hard_and_include_the_usual_one():
    for series in core().encoders:
        labels = [point.label for point in series.points]
        assert series.usual.label in labels
        for count in (0, 1, 2, 5, 99):
            fewer = [point.label for point in series.some(count).points]
            assert series.usual.label in fewer
            assert fewer == [label for label in labels if label in fewer]


def test_quick_and_format_filters():
    study = core().only([ImageFormat.JXL]).quick()
    assert study.formats == [ImageFormat.JXL]
    assert all(s.role != "speed" for s in study.encoders)
    assert all(len(s.points) == 1 for s in study.encoders if s.lossless)
    assert all(len(i.made_by.points) == 1 for i in study.inputs)
    Study.model_validate(study.model_dump())


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"axis": None}, "belong together"),
        ({"values": (10.0, 20.0)}, "need one of `values`"),
        ({"values": (75.0, 101.0)}, "less than or equal to 100"),
        ({"name": "a b"}, "not a usable name"),
        ({"values": (75.0, 75.0)}, "the same"),
        ({"role": "recommended"}, "needs a source"),
        ({"scored_by": "nobody-decode"}, "there is no nobody-decode"),
        ({"axis": "qualty"}, "need one of `values`"),
    ],
)
def test_mistakes_in_a_series_are_refused(change, message):
    with pytest.raises(ValidationError, match=message):
        Series(**WEBP.model_dump() | change)


def test_mistakes_in_a_study_are_refused():
    def study(**given):
        return Study(name="x", dataset="test", **given)

    harder = WEBP.model_copy(update={"name": "slow", "harder_than": "webp"})
    study(encoders=(WEBP, harder))
    with pytest.raises(ValidationError, match="same name"):
        study(encoders=(WEBP, WEBP))
    with pytest.raises(ValidationError, match="before the harder"):
        study(encoders=(harder, WEBP))
    with pytest.raises(ValidationError, match="not in the study"):
        study(encoders=(harder,))
    with pytest.raises(ValidationError, match="is not a decoder"):
        study(decoders=("libwebp-encode",))
    with pytest.raises(ValidationError, match="no inputs"):
        study(decoders=("libwebp-decode",))
    study(decoders=("libwebp-decode",), inputs=(Inputs(made_by=WEBP),))


def test_a_label_names_the_setting():
    jxl = Series(
        name="jxl",
        settings=LibjxlEncode(distance=1.0),
        axis="distance",
        values=(3.0, 1.0, 0.25),
    )
    assert [p.label for p in jxl.points] == [
        "distance-3",
        "distance-1",
        "distance-0.25",
    ]
    assert Series(name="jxl", settings=LibjxlEncode()).usual.label == "fixed"
