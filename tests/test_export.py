"""What the site receives, from a run whose numbers are known."""

import json

import pytest
import sample_run

from bench_lib.analysis import columns, export


@pytest.fixture(scope="module")
def exported(tmp_path_factory):
    folder = tmp_path_factory.mktemp("export")
    export.write(sample_run.write(folder / "run"), folder / "site")
    data = json.loads((folder / "site" / "src" / "data" / "run.json").read_text())
    return data, folder / "site" / "public" / "data"


def test_everything_in_the_study_reaches_the_site(exported):
    data, _ = exported
    names = [s.name for s in sample_run.STUDY.encoders]
    assert [c["name"] for c in data["codecs"]] == [*names, *sample_run.STUDY.decoders]
    drawn = {p["encoder"] for p in data["rate_distortion"]}
    lossy = {s.name for s in sample_run.STUDY.encoders if not s.lossless}
    assert drawn == lossy - {sample_run.TOO_SLOW}
    lossless = {s.name for s in sample_run.STUDY.encoders if s.lossless}
    assert {c["encoder"] for c in data["lossless_checks"]} == lossless
    assert {r["encoder"] for r in data["sizes"]} | {"libjpeg-turbo-encode"} == lossy


def test_what_was_too_slow_says_so_everywhere(exported):
    data, _ = exported
    (codec,) = [c for c in data["codecs"] if c["name"] == sample_run.TOO_SLOW]
    assert codec["over_limit"] == 99 and codec["measured"] == 0
    sizes = [r for r in data["sizes"] if r["encoder"] == sample_run.TOO_SLOW]
    assert {r["verdict"] for r in sizes} == {"over the time limit"}
    (speed,) = [r for r in data["speed"] if r["codec"] == sample_run.TOO_SLOW]
    assert speed["verdict"] == "over the time limit"


def test_the_types_of_the_site_are_the_columns_we_write(exported):
    data, _ = exported
    assert data.keys() == columns.Site.__annotations__.keys()
    assert "\nexport interface SizeRow {\n  encoder: string;\n" in export.typescript()
    assert "  codecs: CodecRow[];" in export.typescript()


def test_there_is_a_download_for_every_table(exported):
    data, downloads = exported
    names = {path.stem.replace("-", "_") for path in downloads.glob("*.csv")}
    assert names == data.keys() - {"run", "scores", "usual"} | {"results"}


def test_a_series_without_any_row_stops_the_export(tmp_path):
    missing = "libwebp-encode"
    rows = [r for r in sample_run.rows() if r["series"] != missing]
    # Of the format's usual encoder nothing could be compared, so leave the others out.
    rows = [r for r in rows if r["format"] != "webp" or r["type"] == "decode"]
    with pytest.raises(ValueError, match=missing):
        export.write(sample_run.write(tmp_path / "run", rows), tmp_path / "site")


def test_an_unfinished_run_is_not_exported(tmp_path):
    run = sample_run.write(tmp_path / "run")
    (run / "plan.json").write_text('{"measurements": 99999}')
    with pytest.raises(ValueError, match="of 99999 measurements"):
        export.write(run, tmp_path / "site")
