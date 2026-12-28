"""Encoder series, the settings doc, and the exact comparison of AVIF decoders."""

import os
import sys

import pytest

from bench_lib.execution import score


def test_variant_series_roundtrip():
    """Secondary-knob variants are distinct series: their ``base@tag``
    impl name must survive the ``BenchmarkTask.name()`` -> ``_parse_command_name``
    round-trip (so report/summary recover the right series, not a corrupted base
    curve), and ``schema_for`` must resolve them with the override folded in."""
    from bench_lib.catalog.registry import IMPLEMENTATIONS
    from bench_lib.catalog.schemas import schema_for
    from bench_lib.execution.scaling import _parse_command_name
    from bench_lib.execution.task import BenchmarkTask

    assert [i for i in IMPLEMENTATIONS if i.variant_kind == "curated"], (
        "expected curated variants from _expand_variants()"
    )
    assert [i for i in IMPLEMENTATIONS if i.variant_kind == "oat"], (
        "expected one-at-a-time (oat) variants from _expand_variants()"
    )
    impl = next(i for i in IMPLEMENTATIONS if i.name == "libjxl-encode@progressive-on")
    schema = schema_for(impl.name)
    assert schema.quality_axis == "distance", "variant keeps the base quality axis"
    assert schema.perf_preset.get("progressive") == "1", "override folded into preset"
    task = BenchmarkTask(
        impl=impl,
        params=schema.quality_params("1.0"),
        label="distance-1.0",
        input_path="data/img.png",
        source_path="data/img.png",
        iterations=1,
        warmup=0,
        threads=1,
        discard_output=False,
        measure_memory=False,
        pin_cores=False,
    )
    parsed = _parse_command_name(task.name())
    assert parsed is not None, f"variant task name did not parse: {task.name()!r}"
    assert parsed["impl"] == "libjxl-encode@progressive-on", parsed
    assert parsed["format"] == "jxl" and parsed["type"] == "encode", parsed
    assert parsed["label"] == "distance-1.0" and parsed["threads"] == 1, parsed


def test_libaom_tune_series():
    """libavif-encode (libaom backend) pins tune=iq on its base series and derives
    one series per comparison tune: ssim by default, ssimulacra2/psnr only under
    --full. SVT-AV1 shares the AVIF schema but must not receive the aom-only knob."""
    from bench_lib.catalog.registry import IMPLEMENTATIONS
    from bench_lib.catalog.schemas import schema_for

    base = schema_for("libavif-encode")
    assert base.perf_preset.get("tune") == "iq", "base series must pin tune=iq"
    assert base.quality_params("65").get("tune") == "iq", "tune must reach the binary"
    kinds = {i.name: i.variant_kind for i in IMPLEMENTATIONS}
    expected = {
        "libavif-encode@tune-ssim": ("curated", "ssim"),
        "libavif-encode@tune-ssimulacra2": ("oat", "ssimulacra2"),
        "libavif-encode@tune-psnr": ("oat", "psnr"),
    }
    for name, (kind, tune) in expected.items():
        assert kinds.get(name) == kind, (
            f"{name}: expected {kind}, got {kinds.get(name)}"
        )
        assert schema_for(name).perf_preset.get("tune") == tune, name
    # No duplicate OAT series for a tune already covered by a named variant.
    tune_series = [n for n in kinds if n.startswith("libavif-encode@tune")]
    assert sorted(tune_series) == sorted(expected), tune_series
    svt = schema_for("svt-av1-encode")
    assert svt.perf_preset["tune"] == "psnr", "SVT-AV1 runs with its own default"
    assert schema_for("svt-av1-encode@tune-iq").perf_preset["tune"] == "iq"
    assert "svt-av1-encode@tune-iq" in kinds


def test_tunables_doc_in_sync():
    """docs/tunables.md must match what the schemas generate — the overview is the
    single in-code source of truth, so drift fails CI (run ./bench docs to fix)."""
    from bench_lib.catalog.document import render_tunables_markdown

    path = os.path.join(os.path.dirname(__file__), "..", "docs", "tunables.md")
    assert os.path.exists(path), "docs/tunables.md missing — run ./bench docs"
    committed = open(path).read()
    assert committed == render_tunables_markdown(), (
        "docs/tunables.md is out of sync with TUNABLE_SCHEMAS; run ./bench docs"
    )


def _planes(width, height, depth, chroma, samples):
    return b"YCBCR %d %d %d %d\n" % (width, height, depth, chroma) + bytes(samples)


def test_planes_exact(tmp_path):
    def compare(a, b):
        (tmp_path / "a").write_bytes(a)
        (tmp_path / "b").write_bytes(b)
        return score._planes_exact(str(tmp_path / "a"), str(tmp_path / "b"))

    # 3x1 in 4:2:0: three luma samples, and two in each chroma plane.
    golden = _planes(3, 1, 8, 420, [10, 11, 12, 1, 2, 3, 4])
    assert compare(golden, golden) == (True, 0)
    # A sample that is a newline does not end the header early.
    newline = _planes(3, 1, 8, 420, [10] * 7)
    assert compare(newline, newline) == (True, 0)
    assert compare(golden, _planes(3, 1, 8, 420, [10, 11, 12, 1, 9, 3, 5])) == (
        False,
        2,
    )
    # 10-bit samples take two bytes but count once.
    assert compare(
        _planes(1, 1, 10, 400, [0x00, 0x01]), _planes(1, 1, 10, 400, [0xFF, 0x02])
    ) == (False, 1)
    # Same bytes, other shape.
    assert compare(_planes(2, 1, 8, 400, [1, 2]), _planes(1, 2, 8, 400, [1, 2])) == (
        False,
        None,
    )

    # A decoder that ignores the option writes a PPM, which is not a result.
    with pytest.raises(RuntimeError, match="no YCbCr planes"):
        compare(golden, b"P6\n1 1\n255\nabc")
    with pytest.raises(RuntimeError, match="truncated"):
        compare(golden, golden[:-1])


def _measure_fake_avif_decoder(tmp_path, monkeypatch, rgb, planes):
    """Measure a decoder that writes ``rgb`` and ``planes`` against a golden one
    that writes a grey pixel."""
    from bench_lib.catalog.model import BenchmarkType, ImageFormat, Implementation
    from bench_lib.execution.task import BenchmarkTask

    def decoder(name, rgb, planes):
        path = tmp_path / name
        path.write_text(
            f"#!{sys.executable}\n"
            "import sys\n"
            "out = sys.argv[sys.argv.index('--output') + 1]\n"
            f"data = {planes!r} if 'planes=true' in sys.argv else {rgb!r}\n"
            "open(out, 'wb').write(data)\n"
        )
        path.chmod(0o755)
        return Implementation(
            name=name,
            build="cpp",
            lang="c",
            bin=str(path),
            type=BenchmarkType.DECODE,
            format=ImageFormat.AVIF,
        )

    golden = decoder(
        "golden",
        b"P6\n1 1\n255\n\x80\x80\x80",
        _planes(1, 1, 8, 444, [128, 128, 128]),
    )
    monkeypatch.setattr(score, "find_implementation_by_name", lambda name: golden)
    monkeypatch.setattr(
        score,
        "_run_iqa",
        lambda *a, **k: {
            "ssimulacra2": 99.0,
            "iw_ssim": 1.0,
            "psnr": 53.0,
            "butteraugli": 0.1,
        },
    )
    source = tmp_path / "source.ppm"
    source.write_bytes(b"P6\n1 1\n255\n\x80\x80\x80")
    encoded = tmp_path / "in.avif"
    encoded.write_bytes(b"avif")
    task = BenchmarkTask(
        impl=decoder("candidate", rgb, planes),
        params={},
        label="quality-80",
        input_path=str(encoded),
        source_path=str(source),
        iterations=1,
        warmup=0,
        threads=1,
        discard_output=False,
        measure_memory=False,
        pin_cores=False,
    )
    staging = tmp_path / "staging"
    staging.mkdir()
    metric, status = score._measure_one(
        task, str(staging), dict(os.environ), score._new_golden_cache(str(staging))
    )
    assert metric is not None and metric["error"] is None, status
    assert [p.name for p in staging.iterdir()] == ["golden"], "temp files must go"
    return metric, status


def test_avif_decoder_with_its_own_rgb_conversion_is_exact(tmp_path, monkeypatch):
    metric, status = _measure_fake_avif_decoder(
        tmp_path,
        monkeypatch,
        b"P6\n1 1\n255\n\x80\x7f\x80",
        _planes(1, 1, 8, 444, [128, 128, 128]),
    )
    assert metric["planes_exact"] is True
    assert metric["planes_diff_count"] == 0
    assert metric["bit_exact"] is False
    assert metric["rgb_max_diff"] == 1
    assert "NOT bit-exact" not in status


def test_avif_decoding_defect_is_reported(tmp_path, monkeypatch):
    # The RGB is identical, so only the planes can show the defect.
    metric, status = _measure_fake_avif_decoder(
        tmp_path,
        monkeypatch,
        b"P6\n1 1\n255\n\x80\x80\x80",
        _planes(1, 1, 8, 444, [128, 128, 129]),
    )
    assert metric["planes_exact"] is False
    assert metric["planes_diff_count"] == 1
    assert metric["bit_exact"] is True
    assert "YCbCr NOT bit-exact" in status
