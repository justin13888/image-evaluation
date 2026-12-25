"""Inputs must be colour-correct, upright, and never reused after a change."""

import io
import os
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageCms

from bench_lib import imageprep
from bench_lib.colour import rgb_profile
from bench_lib.imageprep import cached_encode, cached_ppm


@pytest.fixture(autouse=True)
def cache(tmp_path, monkeypatch):
    monkeypatch.setattr(imageprep, "CACHE_ROOT", str(tmp_path / "cache"))


def _pixels(path):
    return np.asarray(Image.open(path)).astype(int)


def _photo(size=(48, 32)):
    ramp = np.linspace(0, 255, size[0] * size[1] * 3).reshape(size[1], size[0], 3)
    return Image.fromarray(ramp.astype("uint8"))


def test_plain_and_srgb_tagged_images_are_unchanged(tmp_path):
    image = _photo()
    srgb = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    image.save(tmp_path / "plain.png")
    image.save(tmp_path / "tagged.png", icc_profile=srgb)
    for name in ("plain.png", "tagged.png"):
        out = cached_ppm(str(tmp_path / name))
        assert (_pixels(out) == np.asarray(image)).all(), name


def test_other_profiles_are_converted_to_srgb(tmp_path):
    # Rec.2020 primaries with a 2.2 gamma: pure green lies far outside sRGB.
    wide = rgb_profile(
        ((0.708, 0.292), (0.170, 0.797), (0.131, 0.046)), gamma=2.2, name="wide"
    )
    image = Image.new("RGB", (8, 8), (120, 160, 90))
    image.save(tmp_path / "wide.png", icc_profile=wide)
    got = _pixels(cached_ppm(str(tmp_path / "wide.png")))[0, 0]

    reference = ImageCms.profileToProfile(
        image,
        ImageCms.ImageCmsProfile(io.BytesIO(wide)),
        ImageCms.createProfile("sRGB"),
        renderingIntent=ImageCms.Intent.RELATIVE_COLORIMETRIC,
    )
    assert np.abs(got - np.asarray(reference)[0, 0]).max() <= 2
    assert np.abs(got - np.array([120, 160, 90])).max() > 10


def test_exif_orientation_is_applied(tmp_path):
    image = _photo((40, 20))
    exif = Image.Exif()
    exif[0x0112] = 6  # stored sideways; must be turned 90 degrees clockwise
    image.save(tmp_path / "side.png", exif=exif)
    out = Image.open(cached_ppm(str(tmp_path / "side.png")))
    assert out.size == (20, 40)
    expected = image.transpose(Image.Transpose.ROTATE_270)
    assert (np.asarray(out) == np.asarray(expected)).all()


def test_changed_source_gets_a_new_ppm(tmp_path):
    source = tmp_path / "a.png"
    Image.new("RGB", (4, 4), (1, 2, 3)).save(source)
    first = cached_ppm(str(source))
    assert cached_ppm(str(source)) == first
    Image.new("RGB", (4, 4), (9, 9, 9)).save(source)
    os.utime(source, ns=(1, 1))
    second = cached_ppm(str(source))
    assert second != first
    assert (_pixels(second) == 9).all()


def test_nothing_is_written_next_to_the_source(tmp_path):
    source = tmp_path / "corpus" / "a.png"
    source.parent.mkdir()
    _photo().save(source)
    cached_ppm(str(source))
    assert [p.name for p in source.parent.iterdir()] == ["a.png"]


def _encoder(path, body):
    path.write_text(f'#!/bin/sh\nwhile [ "$1" != --output ]; do shift; done\n{body}\n')
    path.chmod(0o755)
    return str(path)


def test_changed_encoder_or_params_get_a_new_file(tmp_path):
    ppm = tmp_path / "a.ppm"
    _photo().save(ppm)
    encoder = _encoder(tmp_path / "enc", 'echo old > "$2"')
    first = cached_encode(encoder, str(ppm), {"q": "80"}, "a.jpg")
    assert cached_encode(encoder, str(ppm), {"q": "80"}, "a.jpg") == first
    assert cached_encode(encoder, str(ppm), {"q": "90"}, "a.jpg") != first
    _encoder(tmp_path / "enc", 'echo new > "$2"')
    second = cached_encode(encoder, str(ppm), {"q": "80"}, "a.jpg")
    assert Path(second).read_text() == "new\n"


def test_interrupted_encode_leaves_nothing_to_reuse(tmp_path):
    ppm = tmp_path / "a.ppm"
    _photo().save(ppm)
    encoder = _encoder(tmp_path / "enc", 'echo half > "$2"; exit 1')
    with pytest.raises(Exception):
        cached_encode(encoder, str(ppm), {}, "a.jpg")
    assert not [p for p in (tmp_path / "cache").rglob("*") if p.is_file()]
