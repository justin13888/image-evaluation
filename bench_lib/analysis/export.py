"""Write what the site needs: one JSON file, and the tables as CSV downloads."""

import json
from pathlib import Path

from bench_lib.analysis import tables
from bench_lib.analysis.targets import TARGETS


def _provenance(run: Path, rows: list[tables.Row]) -> dict:
    manifest = json.loads((run / "quality" / "manifest.json").read_text())
    config = manifest["benchmark_config"]
    images = {r["source_path"] for r in rows}
    # Reasons a reader should not quote these numbers yet.
    limits = []
    if manifest["git"].get("dirty"):
        limits.append("the code had uncommitted changes")
    if config.get("quick") or config.get("quality_steps"):
        limits.append("only some quality settings were measured")
    if config.get("sample"):
        limits.append(f"only {len(images)} photos were used")
    failed = sum(bool(r["error"]) for r in rows)
    if failed:
        limits.append(f"{failed} measurements failed")
    return {
        "dataset": config["dataset"],
        "dataset_description": config["dataset_description"],
        "dataset_homepage": config["dataset_homepage"],
        "dataset_license": config["dataset_license"],
        "processing": config.get("processing", []),
        "photos": [
            facets
            for image, facets in config.get("image_facets", {}).items()
            if image in {Path(path).stem for path in images} and facets.get("camera")
        ],
        "images": len(images),
        "image_names": sorted(Path(path).stem for path in images),
        "measurements": len(rows),
        "date": manifest["timestamp"][:10],
        "commit": manifest["git"]["commit"],
        "cpu": manifest["cpu"],
        "virtual_machine": manifest["timing_conditions"]["virtual_machine"],
        "libraries": manifest["libraries"],
        "limits": limits,
    }


def write(run: str | Path, site: str | Path) -> None:
    run, site = Path(run), Path(site)
    rows = tables.load(run)
    encodes = [r for r in rows if r["type"] == "encode"]
    curves = tables.rate_distortion(encodes)
    published = {
        "rate-distortion": [p for p in curves if p["photo"] == "all"],
        "sizes": tables.sizes(encodes),
        "sizes-in-format": tables.sizes(encodes, reference=None),
        "by-quality": tables.by_quality(encodes),
        "lossless": tables.lossless(encodes),
        "lossless-checks": tables.lossless_checks(encodes),
        "speed": tables.speed(run),
        "decoders": tables.decoders(rows),
        "results": tables.results(encodes),
    }
    data = {
        "run": _provenance(run, encodes),
        "bands": [
            {"name": name, "low": low, "high": high, "metrics": tables.judges(name)}
            for name, (low, high) in tables.BANDS.items()
        ],
        "targets": {
            name: {"tuned_on": t.tuned_on, "evidence": t.evidence}
            for name, t in TARGETS.items()
        },
        # The full results are only a download: no page draws them.
        **{k.replace("-", "_"): v for k, v in published.items() if k != "results"},
    }
    (site / "src" / "data").mkdir(parents=True, exist_ok=True)
    (site / "src" / "data" / "run.json").write_text(json.dumps(data, indent=1) + "\n")
    downloads = site / "public" / "data"
    downloads.mkdir(parents=True, exist_ok=True)
    # Drawn when a reader picks a single photo.
    photos = sorted({p["photo"] for p in curves} - {"all"})
    (downloads / "photos.json").write_text(
        json.dumps({name: [p for p in curves if p["photo"] == name] for name in photos})
    )
    for name, table in published.items():
        (downloads / f"{name}.csv").write_text(tables.render(table, "csv") + "\n")
