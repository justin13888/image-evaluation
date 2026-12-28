"""The codec folders, and what is generated from them."""

import sys
import subprocess
import tomllib
from pathlib import Path

import pytest
from pydantic import ValidationError

from bench_lib.catalog import generate, registry
from bench_lib.catalog.model import Operation, text
from bench_lib.catalog.references import REFERENCE_DECODERS, USUAL_ENCODERS
from bench_lib.catalog.registry import CODECS, NULL_CODECS, PROJECTS
from bench_lib.catalog.settings import LibjxlEncode, LibwebpEncode
from bench_lib.cli import GENERATED

ROOT = Path(__file__).parent.parent


def test_every_codec_folder_is_in_the_catalog():
    folders = {path.parent for path in registry.FOLDERS.glob("*/*/codec.toml")}
    assert folders == set(registry.folders()), "run ./bench review <codec> --accept"
    built = {p.parent for p in registry.FOLDERS.glob("cpp/*/CMakeLists.txt")}
    built |= {p.parent for p in registry.FOLDERS.glob("rust/*/Cargo.toml")}
    assert folders == built


@pytest.mark.parametrize("path", GENERATED)
def test_generated_files_are_current(path):
    assert (ROOT / path).read_text() == GENERATED[path](), "run ./bench docs"


def test_unknown_settings_and_wrong_values_are_refused():
    assert LibwebpEncode(quality=75, method=4).params() == {
        "quality": "75",
        "method": "4",
    }
    for wrong in ({"qualty": 75}, {"quality": 101}, {"quality": "75"}):
        with pytest.raises(ValidationError):
            LibwebpEncode.model_validate(wrong)


def test_values_are_spelled_the_same_everywhere():
    assert [text(v) for v in (1.0, 0.25, 3, True, "iq")] == [
        "1",
        "0.25",
        "3",
        "true",
        "iq",
    ]
    assert LibjxlEncode(distance=1.0).params() == {"distance": "1"}


def test_the_yardsticks_exist():
    for format, name in REFERENCE_DECODERS.items():
        assert CODECS[name].operation == Operation.DECODE
        assert CODECS[name].format == format
    for format, name in USUAL_ENCODERS.items():
        assert CODECS[name].operation == Operation.ENCODE
        assert CODECS[name].format == format
    assert len(NULL_CODECS) == 4


def test_advice_names_real_settings_and_says_where_it_is_from():
    for project in PROJECTS.values():
        for advice in project.recommended:
            names = {s.name for s in CODECS[advice.encoder].settings}
            assert advice.settings.keys() <= names
            assert advice.source and advice.says


def test_a_source_that_nobody_watches_is_refused(tmp_path, monkeypatch):
    folder = tmp_path / "rust" / "fake"
    folder.mkdir(parents=True)
    monkeypatch.setattr(registry, "PROJECT_ROOT", str(tmp_path))
    (folder / "codec.toml").write_text(
        'language = "rust"\nabout = "x"\nthreads = "no"\n'
        '[[tuned_on]]\nmetric = "PSNR"\nsource = "lib/README"\n'
    )
    (folder / "settings.json").write_text("{}")
    lock = folder / "upstream.lock"
    lock.write_text("[versions]\n[cited]\n")
    with pytest.raises(ValueError, match="so it is watched"):
        registry.read(folder)
    lock.write_text('[versions]\n[cited]\n"lib/README" = "abc"\n')
    assert registry.read(folder).tuned_on[0].metric == "PSNR"


def test_descriptions_end_at_a_whole_sentence_or_say_so():
    for codec in CODECS.values():
        for setting in codec.settings:
            said = generate.description(codec, setting)
            assert len(said) <= generate.MAX_DESCRIPTION + 2, setting.name
            assert not said.endswith((" the", " a", ","))


def test_codec_names_stay_in_their_folders():
    """Elsewhere, only the study, the yardsticks and known speed orders name codecs."""
    allowed = {
        "bench_lib/catalog/settings.py",
        "bench_lib/catalog/references.py",
        "bench_lib/study/core.py",
        "bench_lib/analysis/sanity.py",
        "site/src/tables.ts",
    }
    tracked = subprocess.run(
        ["git", "ls-files", "-co", "--exclude-standard", "bench_lib", "site/src"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    names = {name for name in CODECS if not name.startswith("null-")}
    found = [
        f"{path} names {name}"
        for path in tracked
        if path not in allowed and path.endswith((".py", ".ts", ".astro"))
        if (ROOT / path).exists()
        for name in names
        if name in (ROOT / path).read_text()
    ]
    assert not found, "\n".join(found)


def test_every_excluded_setting_has_a_reason():
    for path in registry.FOLDERS.glob("*/*/codec.toml"):
        for name, why in tomllib.loads(path.read_text()).get("excluded", {}).items():
            assert len(why) > 5, f"{path}: {name}"


def test_review_and_docs_work_while_the_core_study_names_a_setting_that_is_gone():
    code = "import sys, bench_lib.cli; sys.exit('bench_lib.study.core' in sys.modules)"
    subprocess.run([sys.executable, "-c", code], check=True)
