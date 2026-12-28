"""
Sanity test for plot generation and report bundling.

Constructs small synthetic inputs and exercises:
  - bench_lib.summary.generate_summary on hyperfine-like timing JSON (perf),
  - generate_summary on quality metrics (tables-only: BD-rate + Pareto front),
  - bench_lib.report.generate_report_html on a fake bundle: perf charts stay
    base64 PNGs, the quality suite is interactive with the raw metrics embedded.
"""

import os
import re
import sys
import json

import pytest

from bench_lib import runner
from bench_lib.plotting import decoder_fidelity
from bench_lib.report import generate_report_html
from bench_lib.summary import generate_summary
from bench_lib.models import image_slug, slug

_EXT = {"jpeg": "jpg", "png": "png", "webp": "webp", "avif": "avif", "jxl": "jxl"}


def _asset_paths(impl, fmt, label, img, decode=False):
    """Bundle-relative (asset_path, source_asset) for a synthetic row, mirroring
    BenchmarkTask.asset_relpath: encoders nest under the impl, decoders share an
    _inputs/ dir, and every source resolves to one PNG under _sources/."""
    ext = _EXT.get(fmt, fmt)
    base = (
        f"assets/{fmt}/_inputs/{slug(label)}"
        if decode
        else f"assets/{fmt}/{slug(impl)}/{slug(label)}"
    )
    return f"{base}/{image_slug(img)}.{ext}", f"assets/_sources/{image_slug(img)}.png"


def _metric(
    impl,
    fmt,
    label,
    bpp,
    ss,
    psnr,
    iw_ssim=None,
    butteraugli=None,
    img="file.png",
    time_s=0.0,
):
    axis = "quality"
    asset_path, source_asset = _asset_paths(impl, fmt, label, img)
    return {
        "name": f"{impl} ({fmt}, encode, {label}, t0, {img})",
        "impl": impl,
        "lang": "rust",
        "build": "rust",
        "label": label,
        "params": f"{axis}={label.split('-')[-1]}",
        "quality_axis": axis,
        "quality_value": label.split("-")[-1],
        "input_path": f"data/{img}",
        "source_path": f"data/{img}",
        "filesize": int(bpp * 1000),
        "ssimulacra2": ss,
        "psnr": psnr,
        "iw_ssim": iw_ssim,
        "butteraugli": butteraugli,
        "error": None,
        "bit_exact": None,
        "type": "encode",
        "format": fmt,
        "lossless": False,
        "width": 100,
        "height": 100,
        "megapixels": 0.01,
        "bpp": bpp,
        "time_s": time_s,
        "asset_path": asset_path,
        "source_asset": source_asset,
    }


def _decode(impl, fmt, label, bpp, psnr, time_s, img="file.png"):
    """A golden-basis decode row (issue #21/#46): PSNR vs the golden decoder is
    None for a bit-exact path, finite for an approximate one; ``time_s`` is the
    one-pass decode time that feeds the speed-vs-bitrate scatter."""
    asset_path, source_asset = _asset_paths(impl, fmt, label, img, decode=True)
    return {
        "name": f"{impl} ({fmt}, decode, {label}, t0, {img})",
        "impl": impl,
        "lang": "rust",
        "build": "rust",
        "label": label,
        "params": "",
        "quality_axis": "quality",
        "quality_value": label.split("-")[-1],
        "input_path": f"data/{img}",
        "source_path": f"data/{img}",
        "filesize": int(bpp * 1000),
        "ssimulacra2": None,
        "psnr": psnr,
        "iw_ssim": None,
        "butteraugli": None,
        "error": None,
        "type": "decode",
        "metric_basis": "golden",
        "format": fmt,
        "lossless": False,
        "width": 100,
        "height": 100,
        "megapixels": 0.01,
        "bpp": bpp,
        "time_s": time_s,
        "asset_path": asset_path,
        "source_asset": source_asset,
    }


def test_timing_summary(tmp_path):
    """Perf timing summary from hyperfine-like JSON."""

    def result(command, mean, stddev):
        return {
            "command": command,
            "mean": mean,
            "stddev": stddev,
            "min": mean - stddev,
            "max": mean + stddev,
            "times": [mean, mean + stddev, mean - stddev],
        }

    data = {
        "results": [
            result("implA (jpeg, decode, perf, t1, file.jpg)", 0.050, 0.005),
            result("implA (jpeg, decode, perf, t0, file.jpg)", 0.030, 0.004),
            result("implB (jpeg, decode, perf, t1, file.jpg)", 0.080, 0.008),
            result("implB (jpeg, decode, perf, t0, file.jpg)", 0.045, 0.006),
        ]
    }
    tmpdir = str(tmp_path)
    os.makedirs(tmpdir, exist_ok=True)
    raw = os.path.join(tmpdir, "raw.json")
    with open(raw, "w") as f:
        json.dump(data, f)
    generate_summary(tmpdir, raw, None)
    files = os.listdir(tmpdir)
    assert any(f.endswith(".svg") for f in files), "expected a timing plot (SVG)"
    assert "summary.md" in files


def test_quality_summary(tmp_path):
    """Quality summary is tables-only now (interactive curves live in
    report.html): BD-rate + Pareto front + a link to report.html, and no chart
    PNGs are emitted for the quality suite."""
    metrics = []
    # Two JPEG implementations, a multi-point sweep so BD-rate is computable.
    sweep = [(0.3, 60.0, 30.0), (0.6, 78.0, 36.0), (1.0, 88.0, 41.0), (1.6, 94.0, 46.0)]
    for bpp, ss, psnr in sweep:
        metrics.append(
            _metric("libjpeg-turbo-encode", "jpeg", f"quality-{int(ss)}", bpp, ss, psnr)
        )
        # A slightly better competitor (same quality at lower bpp).
        metrics.append(
            _metric(
                "mozjpeg-encode", "jpeg", f"quality-{int(ss)}", bpp * 0.85, ss, psnr
            )
        )
    tmpdir = str(tmp_path)
    os.makedirs(tmpdir, exist_ok=True)
    generate_summary(tmpdir, None, metrics)
    files = os.listdir(tmpdir)
    txt = open(os.path.join(tmpdir, "summary.md")).read()
    assert not any(
        f.startswith(("rd_curve_", "impl_comparison_", "format_comparison"))
        for f in files
    ), "quality suite must not pre-render chart PNGs anymore"
    assert "BD-rate" in txt, "expected BD-rate table"
    assert "Pareto front" in txt, "expected Pareto best-of-format table"
    assert "report.html" in txt, "summary should point to the interactive report"


def test_report_html(tmp_path):
    """Self-contained report.html: perf charts are base64 SVGs; the quality
    suite is interactive with the raw metrics embedded inline (recomputable)."""
    bundle = str(tmp_path)
    perf = os.path.join(bundle, "performance")
    qual = os.path.join(bundle, "quality")
    os.makedirs(perf, exist_ok=True)
    os.makedirs(qual, exist_ok=True)
    # Minimal placeholder perf SVG (content irrelevant; report just base64s it).
    with open(os.path.join(perf, "jpeg_encode_perf_results.svg"), "w") as f:
        f.write('<svg xmlns="http://www.w3.org/2000/svg"></svg>')
    # Real quality metrics (incl. SSIM higher-better and Butteraugli lower-better)
    # so all four metric series are exercised in the interactive path. Two
    # distinct images per operating point so the aggregation path (mean across
    # >1 image) and the distinct-image count are exercised.
    metrics = []
    for img in ("img_a.png", "img_b.png"):
        # Varied time_s so the encode-time bubble scale has spread to encode.
        metrics += [
            _metric(
                "libjpeg-turbo-encode",
                "jpeg",
                "quality-60",
                0.30,
                60.0,
                30.0,
                0.95,
                2.1,
                img=img,
                time_s=0.02,
            ),
            _metric(
                "libjpeg-turbo-encode",
                "jpeg",
                "quality-90",
                1.00,
                90.0,
                42.0,
                0.99,
                0.6,
                img=img,
                time_s=0.08,
            ),
            _metric(
                "mozjpeg-encode",
                "jpeg",
                "quality-60",
                0.25,
                60.0,
                30.0,
                0.95,
                2.0,
                img=img,
                time_s=0.12,
            ),
            _metric(
                "mozjpeg-encode",
                "jpeg",
                "quality-90",
                0.85,
                90.0,
                42.0,
                0.99,
                0.5,
                img=img,
                time_s=0.45,
            ),
        ]
    # A legitimate low-quality point with negative SSIMULACRA2 — must survive.
    metrics.append(
        _metric(
            "jpeg-encoder-encode",
            "jpeg",
            "quality-10",
            1.10,
            -40.0,
            11.0,
            0.40,
            12.0,
            img="img_a.png",
            time_s=0.03,
        )
    )
    # Lossless encode rows (issue #26) so the size-vs-effort bubble path renders;
    # decode rows (golden basis) so the decoder speed-vs-bitrate scatter renders,
    # mixing a bit-exact decoder (psnr None) with an approximate one (finite psnr).
    for img in ("img_a.png", "img_b.png"):
        for eff, bpp, t in (("effort-1", 9.0, 0.05), ("effort-9", 7.5, 0.40)):
            row = _metric(
                "libpng-encode",
                "png",
                eff,
                bpp,
                100.0,
                None,
                1.0,
                0.0,
                img=img,
                time_s=t,
            )
            row["lossless"] = True
            metrics.append(row)
        metrics += [
            _decode("libwebp-decode", "webp", "quality-60", 0.30, None, 0.004, img=img),
            _decode("libwebp-decode", "webp", "quality-90", 1.00, None, 0.011, img=img),
            _decode(
                "zune-jpeg-decode", "jpeg", "quality-60", 0.30, 48.5, 0.006, img=img
            ),
            _decode(
                "zune-jpeg-decode", "jpeg", "quality-90", 1.00, 51.0, 0.015, img=img
            ),
        ]
    with open(os.path.join(qual, "metrics.json"), "w") as f:
        json.dump(metrics, f)
    # A manifest carrying the run's benchmark_config so the report can describe
    # the dataset (name + source link) and run configuration.
    with open(os.path.join(qual, "manifest.json"), "w") as f:
        json.dump(
            {
                "git": {
                    "commit": "0123456789abcdef0123456789abcdef01234567",
                    "dirty": True,
                },
                "benchmark_config": {
                    "suite": "quality",
                    "dataset": "div2k",
                    "dataset_description": "DIV2K selected subset",
                    "dataset_homepage": "https://data.vision.ee.ethz.ch/cvl/DIV2K/",
                    "sample": None,
                    "formats": ["jpeg"],
                    "mode": "both",
                    "quality_steps": None,
                    "quick": False,
                },
            },
            f,
        )

    out = generate_report_html(bundle, generated_at="2026-01-01T00:00:00Z")
    html = open(out).read()
    # Perf charts remain embedded images; nothing is loaded externally.
    assert "data:image/svg+xml;base64," in html, "perf images must be embedded as SVG"
    assert 'src="http' not in html and "src='http" not in html, "no external images"
    assert "Performance" in html and "Quality" in html
    # Quality is interactive: raw data embedded + the chart engine inlined.
    assert 'id="quality-metrics"' in html, "raw metrics must be embedded inline"
    assert "quality-app" in html and "renderXYChart" in html, "chart engine inlined"
    embedded = json.loads(
        re.search(
            r'<script id="quality-metrics" type="application/json">(.*?)</script>',
            html,
            re.S,
        ).group(1)
    )
    assert len(embedded) == len(metrics), "all raw rows must round-trip into the report"
    assert any(r["ssimulacra2"] < 0 for r in embedded), (
        "negative-score tail must survive"
    )
    assert all("iw_ssim" in r and "butteraugli" in r for r in embedded), (
        "ssim + butteraugli must round-trip into the report"
    )
    assert "Butteraugli" in html, "Butteraugli metric must be wired into the report"
    # Rate-distortion is one full-width chart per metric, each overlaying every
    # selected format's encoders (the per-format tabs are gone — format is a
    # filter dimension, not a tab).
    assert "id='q-rd'" in html or 'id="q-rd"' in html, (
        "rate-distortion mount point must be present"
    )
    assert "renderRD" in html and "seriesForView" in html, (
        "the cross-format rate-distortion engine must be inlined"
    )
    # No-scroll dashboard: a left-rail nav drives a single-graph stage; run config
    # and environment live behind an Information modal.
    assert "id='dash-stage'" in html and "id='dash-nav'" in html, (
        "the dashboard stage + nav rail mounts must be present"
    )
    assert "renderNav" in html and "showGraph" in html, (
        "the dashboard navigation engine must be inlined"
    )
    assert "id='dash-info-btn'" in html and "openInfoModal" in html, (
        "the Information modal trigger + engine must be present"
    )
    # An X-axis chooser + a log/linear scale toggle (button groups) switch the
    # shared X axis (size / encode / decode time); a centralized filter bar
    # controls formats + implementations + metrics across every chart.
    assert "setAxis" in html and "state.xLog" in html, (
        "the X-axis + scale controls must be wired into the engine"
    )
    assert "Logarithmic" in html and "Linear" in html, (
        "the log/linear scale toggle must be present"
    )
    assert "q-filterbar" in html and "renderFilterBar" in html, (
        "the centralized floating filter bar mount + engine must be present"
    )
    assert "formatsOff" in html and "applyGalleryFilter" in html, (
        "the format filter must reach both interactive charts and static galleries"
    )
    assert "data-chart-section=" in html, (
        "static suites must be wrapped so the format filter can hide an empty one"
    )
    assert "decode_time_s" in html, (
        "decode-time axis must be wired into the engine (measured, never joined)"
    )
    # Dataset & Run Configuration: the report must describe what was benchmarked
    # and link to the dataset's source.
    assert "Dataset &amp; Run Configuration" in html, (
        "report must surface the dataset / run configuration (title case)"
    )
    assert "div2k" in html, "dataset name must be shown"
    assert "https://data.vision.ee.ethz.ch/cvl/DIV2K/" in html, (
        "dataset source link must be shown"
    )
    assert "jpeg" in html and "Formats" in html, "run formats must be shown"
    # Provenance: the run's commit must link back to the exact source tree, and a
    # dirty working tree must be flagged.
    assert (
        "github.com/justin13888/image-evaluation/tree/"
        "0123456789abcdef0123456789abcdef01234567" in html
    ), "commit must link to the GitHub source tree"
    assert " (dirty)" in html, "dirty working tree must be flagged"
    # Aggregation disclosure: the mount point exists and the engine knows how to
    # state mean-across-N-images vs single-image, with known-range axes.
    assert "id='q-aggregation'" in html or 'id="q-aggregation"' in html, (
        "aggregation note mount point must be present"
    )
    assert "arithmetic average" in html, "aggregation note must explain the mean"
    assert "hardHi" in html, "known-range axis scaling must be wired into the engine"
    # Time dimension (issue #46): a contextual "show time" toggle in the controls
    # box (encode-time bubbles on the rate-distortion + lossless-effort charts),
    # the bubble-sizing engine inlined, and decode times + fidelity round-tripping
    # into the decoder summary the speed-vs-bitrate scatter draws from.
    assert "showTime" in html, "show-time state must be in the engine"
    assert "timeScale" in html and "sizeLegendHTML" in html, (
        "encode-time bubble sizing + size legend must be wired into the engine"
    )
    assert "renderDecoderChart" in html, (
        "decoder speed-vs-bitrate scatter must be inlined"
    )
    decoders = json.loads(
        re.search(
            r'<script id="quality-decoders" type="application/json">(.*?)</script>',
            html,
            re.S,
        ).group(1)
    )
    assert "libwebp-decode" in decoders and "zune-jpeg-decode" in decoders, (
        "both decoders must reach the decoder summary"
    )
    assert decoders["libwebp-decode"]["bit_exact"], (
        "libwebp-decode is bit-exact (psnr None)"
    )
    assert not decoders["zune-jpeg-decode"]["bit_exact"], (
        "zune-jpeg-decode has finite PSNR vs golden — an approximate path"
    )
    assert any(
        isinstance(p.get("time_s"), (int, float)) and p["time_s"] > 0
        for p in decoders["zune-jpeg-decode"]["points"]
    ), "decode time must round-trip into the points the scatter is drawn from"
    # A non-bit-exact lossy decode is EXPECTED (faithful) for a non-normative
    # format (JPEG, lossy JXL) and a genuine failure for a normative one (WebP),
    # so the report can present the former neutrally instead of as a red failure.
    assert decoders["zune-jpeg-decode"]["approx_expected"] is True, (
        "JPEG lossy decode: non-bit-exactness vs golden is expected (faithful)"
    )
    assert decoders["libwebp-decode"]["approx_expected"] is False, (
        "WebP inverse transform is normative — bit-exact is required"
    )
    assert "q-approx" in html and "vs golden (faithful)" in html, (
        "expected-approximate decoders must render neutrally, not as a failure"
    )
    # Each correctness graph (lossless efficiency, decoder fidelity, BD-rate)
    # carries a concise blue definition note.
    assert html.count("q-fidelity-note") >= 3, (
        "each correctness section needs a blue definition note"
    )
    assert "Reading this table" in html and "faithful, not broken" in html, (
        "decoder fidelity note must define bit-exact/basis and why lossy isn't exact"
    )
    assert "decoded to exactly the original pixels" in html, (
        "lossless note must say what the check found"
    )
    assert "negative = fewer bits for the same quality" in html, (
        "BD-rate note must define the sign convention"
    )
    # Series visibility folds into the Tests filter: each test checkbox carries a
    # colour swatch (q-fb-sw) and toggles state.implsOff, so there are no separate
    # per-chart legends — and toggling a test re-renders every chart and table.
    assert "q-chip static" not in html, "there must be no static legend chips"
    assert "q-fb-sw" in html and "implsOff" in html, (
        "series toggles must live on the swatched Tests filter checkboxes"
    )
    # Per-point image gallery (this feature): the rows carry their image paths,
    # those round-trip into the embedded metrics, and the lightbox engine that
    # makes points clickable is inlined.
    assert all("asset_path" in r and "source_asset" in r for r in embedded), (
        "asset_path + source_asset must round-trip into the report"
    )
    assert any(
        r["asset_path"] and r["asset_path"].startswith("assets/") for r in embedded
    ), "rows must reference their image under assets/"
    assert "openLightbox" in html and "q-lightbox" in html, (
        "the per-point lightbox engine must be inlined"
    )
    assert "HAS_ASSETS" in html, "the engine must gate clickability on captured images"
    assert "click to view images" in html or "opens that point's images" in html, (
        "points must advertise that they open an image gallery"
    )


def test_variant_series_roundtrip():
    """Secondary-knob variants (issue #4) are distinct series: their ``base@tag``
    impl name must survive the ``BenchmarkTask.name()`` -> ``_parse_command_name``
    round-trip (so report/summary recover the right series, not a corrupted base
    curve), and ``schema_for`` must resolve them with the override folded in."""
    from bench_lib.models import IMPLEMENTATIONS, BenchmarkTask, schema_for
    from bench_lib.summary import _parse_command_name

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
    from bench_lib.models import IMPLEMENTATIONS, schema_for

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
    from bench_lib.tunables_doc import render_tunables_markdown

    path = os.path.join(os.path.dirname(__file__), "..", "docs", "tunables.md")
    assert os.path.exists(path), "docs/tunables.md missing — run ./bench docs"
    committed = open(path).read()
    assert committed == render_tunables_markdown(), (
        "docs/tunables.md is out of sync with TUNABLE_SCHEMAS; run ./bench docs"
    )


def test_asset_paths():
    """Deterministic asset grouping: an encoder nests its artifact under
    <fmt>/<impl>/<label>, every decoder of one input shares a single _inputs/
    file (deduped), the path is stable across calls (unlike identifier(), which
    is random by design), and the source resolves to one PNG."""
    from bench_lib.models import IMPLEMENTATIONS, BenchmarkTask

    by_name = {i.name: i for i in IMPLEMENTATIONS}
    enc = by_name["image-png-encode"]
    dec_a = by_name["libpng-decode"]
    dec_b = by_name["zune-png-decode"]

    def mk(impl, label, ip, sp):
        return BenchmarkTask(
            impl=impl,
            params={},
            label=label,
            input_path=ip,
            source_path=sp,
            iterations=1,
            warmup=0,
            threads=1,
            discard_output=False,
            measure_memory=False,
            pin_cores=False,
        )

    src = "vendor/codec-corpus/clic2025/final-test/AbC123.ppm"
    enc_t = mk(enc, "compression-best", src, src)
    assert (
        enc_t.asset_relpath()
        == "assets/png/image-png-encode/compression-best/abc123.png"
    )
    assert enc_t.source_asset_relpath() == "assets/_sources/abc123.png"
    # Deterministic across calls; identifier() is intentionally not.
    assert enc_t.asset_relpath() == enc_t.asset_relpath()
    assert enc_t.identifier() != enc_t.identifier()

    # Two decoders of the same input bitstream dedup to one _inputs/ file.
    inp = "vendor/codec-corpus/clic2025/final-test/AbC123.compression-best.png"
    da = mk(dec_a, "compression-best", inp, src)
    db = mk(dec_b, "compression-best", inp, src)
    assert da.asset_relpath() == "assets/png/_inputs/compression-best/abc123.png"
    assert da.asset_relpath() == db.asset_relpath(), (
        "decoders must share one input asset"
    )


def _planes(width, height, depth, chroma, samples):
    return b"YCBCR %d %d %d %d\n" % (width, height, depth, chroma) + bytes(samples)


def test_planes_exact(tmp_path):
    def compare(a, b):
        (tmp_path / "a").write_bytes(a)
        (tmp_path / "b").write_bytes(b)
        return runner._planes_exact(str(tmp_path / "a"), str(tmp_path / "b"))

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
    from bench_lib.models import (
        BenchmarkTask,
        BenchmarkType,
        ImageFormat,
        Implementation,
    )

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
    monkeypatch.setattr(runner, "find_implementation_by_name", lambda name: golden)
    monkeypatch.setattr(
        runner,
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
    metric, status = runner._measure_one(
        task, str(staging), dict(os.environ), runner._new_golden_cache(str(staging))
    )
    assert metric["error"] is None, status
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


def test_avif_decoders_are_judged_on_planes(tmp_path):
    def row(impl, planes_exact, rgb_max_diff, psnr, img="a.png"):
        return _decode(impl, "avif", "quality-80", 1.0, psnr, 0.1, img=img) | {
            "bit_exact": rgb_max_diff == 0,
            "rgb_max_diff": rgb_max_diff,
            "planes_exact": planes_exact,
        }

    unchecked = _decode("old-decode", "avif", "quality-80", 1.0, 50.0, 0.1)
    metrics = [
        row("own-rgb-decode", True, 1, 60.0),
        row("own-rgb-decode", True, 0, None, img="b.png"),
        row("broken-decode", True, 0, None),
        row("broken-decode", False, 0, None, img="b.png"),
        unchecked,
    ]
    decoders = decoder_fidelity(metrics)
    assert decoders["own-rgb-decode"]["bit_exact"] is True
    assert decoders["own-rgb-decode"]["rgb_max_diff"] == 1
    assert decoders["broken-decode"]["bit_exact"] is False
    assert decoders["old-decode"]["bit_exact"] is None
    assert not any(d["approx_expected"] for d in decoders.values())

    generate_summary(str(tmp_path), None, metrics)
    summary = (tmp_path / "summary.md").read_text()
    assert "∞ (YCbCr bit-exact); RGB differs by up to 1/255" in summary
    assert "YCbCr not bit-exact; RGB identical" in summary
    assert "YCbCr not checked" in summary
