"""Optional: what the speed setting of each lossy encoder buys, at one quality."""

from collections import defaultdict
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt

from bench_lib.execution.plan import encoder_tasks
from bench_lib.execution.scaling import largest
from bench_lib.execution.task import Task
from bench_lib.imageprep import cached_ppm, image_pixels
from bench_lib.study.model import Effort

CHARTS = {"time_s": "Seconds", "bpp": "Bits per pixel", "ssimulacra2": "SSIMULACRA2"}


def effort_tasks(effort: Effort, sources: list[str]) -> list[Task]:
    """On photos scaled down to one size, so that slow settings stay affordable."""
    pixels = int(effort.megapixels * 1e6)
    photos = [
        cached_ppm(source, min(pixels, image_pixels(source)), "-effort")
        for source in largest(sources, effort.photos)
    ]
    return encoder_tasks(effort.series, photos)


def report(folder: Path, rows: Sequence[Mapping[str, Any]]) -> None:
    """``summary.md``, and charts per format and setting. Each point is the mean over
    all photos; one that failed on any photo has none."""
    groups: dict[tuple, list[Mapping[str, Any]]] = defaultdict(list)
    for r in rows:
        groups[r["format"], r["series"], r["label"]].append(r)
    lines = [
        "# Speed settings\n",
        "At one quality setting, which each speed may turn into another quality. "
        "Times are of a single run on a busy machine, so they are rough.\n",
        "| Format | Encoder | Setting | Seconds | Bits per pixel | SSIMULACRA2 |",
        "|---|---|---|---|---|---|",
    ]
    curves: dict[tuple, dict[str, list]] = defaultdict(lambda: defaultdict(list))
    for (format, series, label), found in groups.items():
        failed = next((r["error"] for r in found if r["error"]), None)
        if failed:
            lines.append(f"| {format} | {series} | {label} | {failed} | – | – |")
            continue
        mean = {k: sum(r[k] for r in found) / len(found) for k in CHARTS}
        cells = " | ".join(f"{mean[k]:.4g}" for k in CHARTS)
        lines.append(f"| {format} | {series} | {label} | {cells} |")
        setting, _, value = label.rpartition("-")
        # Different settings never share an axis: a higher `speed` is faster, a higher
        # `effort` slower.
        curves[format, setting][series].append((float(value), mean))
    for (format, setting), by_series in curves.items():
        for key, title in CHARTS.items():
            figure, axes = plt.subplots(figsize=(7, 5))
            for series, points in by_series.items():
                axes.plot(
                    [value for value, _ in points],
                    [mean[key] for _, mean in points],
                    "o-",
                    label=series,
                )
            axes.set(xlabel=setting, ylabel=title, title=f"{format}: {title}")
            axes.grid(True, ls=":", alpha=0.4)
            axes.legend(fontsize=8)
            figure.savefig(folder / f"{format}-{setting}-{key}.svg")
            plt.close(figure)
    (folder / "summary.md").write_text("\n".join(lines) + "\n")
