"""The RAW developer against published reference values."""

import numpy as np
import pytest

from bench_lib.colour import DISPLAY_P3, REC2020, SRGB, linear_rgb_matrix
from bench_lib.datasets import develop, manifest


def test_primaries_match_published_conversions():
    # CSS Color 4 reference values for pure Display P3 red and green in sRGB.
    to_srgb = linear_rgb_matrix(DISPLAY_P3, SRGB)
    assert to_srgb @ [1, 0, 0] == pytest.approx([1.2249, -0.0420, -0.0197], abs=1e-3)
    assert to_srgb @ [0, 1, 0] == pytest.approx([-0.2249, 1.0420, -0.0786], abs=1e-3)
    # ITU-R BT.2087: BT.709 red in BT.2020.
    to_2020 = linear_rgb_matrix(SRGB, REC2020)
    assert to_2020 @ [1, 0, 0] == pytest.approx([0.6274, 0.0691, 0.0164], abs=1e-3)


@pytest.mark.parametrize(
    ("nits", "code"), [(0, 0.0), (100, 0.5081), (203, 0.5807), (1000, 0.7518)]
)
def test_pq_matches_bt2408(nits, code):
    assert develop.pq_encode(np.array(float(nits))) == pytest.approx(code, abs=2e-4)


@pytest.mark.parametrize("white", [1.0, 1.5, 4.0])
def test_shoulder_is_monotonic_smooth_and_reaches_white(white):
    x = np.linspace(0, white, 4001)
    y = develop.shoulder(x, white)
    assert (np.diff(y) >= 0).all()
    assert y[-1] == pytest.approx(1.0, abs=1e-6)
    below = x <= min(develop.SHOULDER_START, white)
    assert (y[below] == x[below]).all()
    if white > 1:
        slope = np.diff(y) / np.diff(x)
        assert np.abs(np.diff(slope)).max() < 0.01


@pytest.mark.parametrize("track", ["srgb", "p3", "hdr"])
def test_grey_stays_neutral(track):
    ramp = np.repeat(np.linspace(0, 1, 64, dtype="f4")[None, :, None], 3, axis=2)
    out = develop.encode_track(ramp, 2.0, track).astype(int)
    assert np.ptp(out, axis=2).max() <= (0 if track == "srgb" else 8)
    assert (np.diff(out[0, :, 0]) >= 0).all()


def test_exposure_is_bounded():
    dark = np.full((8, 8, 3), 1e-4, dtype="f4")
    bright = np.full((8, 8, 3), 0.9, dtype="f4")
    assert develop.exposure_gain(dark) == 4.0
    assert develop.exposure_gain(bright) == 1.0
    assert develop.exposure_gain(np.full((8, 8, 3), 0.09, "f4")) == pytest.approx(2)


def test_ppm_round_trips_at_both_depths(tmp_path):
    linear = np.random.default_rng(1).random((300, 7, 3), dtype="f4")
    for track, kind in (("srgb", "u1"), ("p3", ">u2"), ("hdr", ">u2")):
        path = str(tmp_path / f"{track}.ppm")
        develop.write_ppm(path, linear, 1.5, track)
        header, data = open(path, "rb").read().split(b"5\n", 1)
        assert header.startswith(b"P6\n7 300\n")
        got = np.frombuffer(data, kind).reshape(300, 7, 3)
        assert (got == develop.encode_track(linear, 1.5, track)).all()


def test_downscale_keeps_light_level():
    checker = (np.indices((64, 64)).sum(0) % 2).astype("f4")
    small = develop.resize_linear(np.repeat(checker[..., None], 3, 2), 16)
    assert small.shape == (16, 16, 3)
    assert small.mean() == pytest.approx(0.5, abs=0.01)


def test_every_shared_manifest_is_valid():
    found = manifest.load_all()
    raw = found["mirrorless-raw"]
    assert len(raw.image) == 24 == len({i.camera for i in raw.image})
    assert all(i.url and i.sha256 for i in raw.image)


def test_misread_black_level_is_refused():
    develop.check_levels([511, 511, 512, 512], 16383)
    # What LibRaw 0.22 reports for a Canon EOS R6 Mark III.
    with pytest.raises(develop.UnsupportedRaw):
        develop.check_levels([0, 58, 145, 113], 16383)


@pytest.mark.parametrize(("filters", "limited"), [(6, True), (2, False)])
def test_only_x_trans_is_demosaiced_on_one_thread(monkeypatch, filters, limited):
    import rawpy
    from threadpoolctl import threadpool_info

    def threads():
        pools = [p for p in threadpool_info() if p["user_api"] == "openmp"]
        assert pools, "LibRaw's thread pool must be one that can be limited"
        return [p["num_threads"] for p in pools]

    class Raw:
        black_level_per_channel = (0, 0, 0, 0)
        white_level = 1023
        raw_pattern = np.zeros((filters, filters))

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def postprocess(self, **_):
            seen.extend(threads())
            return np.zeros((1, 1, 3), dtype=np.uint16)

    seen: list[int] = []
    monkeypatch.setattr(rawpy, "imread", lambda _: Raw())
    before = threads()
    develop.load_raw("photo.raf")
    assert seen == ([1] * len(before) if limited else before)
    assert threads() == before
