"""Datasets are verified, private when they should be, and named safely."""

import numpy as np
import pytest
from PIL import Image

from bench_lib.datasets import manifest, registry
from bench_lib.datasets.add import add_dataset


@pytest.fixture(autouse=True)
def workspace(tmp_path, monkeypatch):
    monkeypatch.setattr(manifest, "LOCAL", tmp_path / "local")
    monkeypatch.setattr("bench_lib.datasets.add.LOCAL", tmp_path / "local")
    registry.datasets.cache_clear()
    yield
    registry.datasets.cache_clear()


def _photos(folder, count=3):
    folder.mkdir()
    for n in range(count):
        noise = np.random.default_rng(n).integers(0, 255, (8, 8, 3), "u1")
        exif = Image.Exif()
        exif[0x013B] = "A Real Name"
        Image.fromarray(noise).save(folder / f"Holiday at home {n}.png", exif=exif)


def test_own_photos_stay_private_and_anonymous(tmp_path):
    _photos(tmp_path / "in")
    path, skipped = add_dataset(tmp_path / "in", "mine", False, "Private")
    assert not skipped
    written = path.read_text()
    assert "Holiday" not in written and "A Real Name" not in written
    added = registry.get("mine")
    assert not added.manifest.publish_images
    files = registry.files("mine")
    assert len(files) == 3
    assert all("Holiday" not in f and "img-" in f for f in files)


def test_a_sample_prepares_only_its_own_photos(tmp_path, monkeypatch):
    _photos(tmp_path / "in")
    add_dataset(tmp_path / "in", "mine", False, "Private")
    fetched = []
    fetch = registry._fetch
    monkeypatch.setattr(
        registry, "_fetch", lambda m, i: fetched.append(i.id) or fetch(m, i)
    )
    assert len(registry.files("mine", sample=1)) == len(fetched) == 1
    assert registry.files("mine", sample=1) == registry.files("mine", sample=1)


def test_changed_photo_is_refused(tmp_path):
    _photos(tmp_path / "in", 1)
    add_dataset(tmp_path / "in", "mine", False, "Private")
    (tmp_path / "in" / "Holiday at home 0.png").write_bytes(b"changed")
    with pytest.raises(RuntimeError, match="SHA-256"):
        registry.files("mine")


def test_names_cannot_collide_or_escape(tmp_path):
    _photos(tmp_path / "in", 1)
    for name in ("kodak", "../escape", "Has Space"):
        with pytest.raises(ValueError):
            add_dataset(tmp_path / "in", name, False, "Private")


def test_unknown_dataset_lists_the_known_ones():
    with pytest.raises(ValueError, match="mirrorless-raw-2048"):
        registry.get("nope")


def test_eight_bit_datasets_have_no_wide_gamut_version():
    with pytest.raises(ValueError, match="8-bit"):
        registry.files("kodak", "p3")
