"""Optional: how time grows with the size of a photo.

Each photo is scaled down to several sizes, so only the size differs. Every codec is
timed on each at its usual setting, and ``time = c * pixels^k`` is fitted. A ``k`` of 1
means that twice the pixels take twice the time."""

import os
from collections import defaultdict
from dataclasses import replace
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np

from bench_lib.catalog.registry import CODECS
from bench_lib.execution.plan import encode_input
from bench_lib.execution.score import TooSlow, probe
from bench_lib.execution.task import Task
from bench_lib.execution.timing import time_tasks
from bench_lib.imageprep import cached_ppm, image_pixels
from bench_lib.study.model import Scaling, Study


def largest(sources: list[str], count: int) -> list[str]:
    return sorted(sources, key=lambda path: (-image_pixels(path), path))[:count]


def _sizes(scaling: Scaling, sources: list[str]) -> list[list[tuple[str, str]]]:
    """For each photo, a label and a picture per size. Never larger than the photo."""
    return [
        [
            (f"mp-{size:g}", cached_ppm(source, int(size * 1e6), f"-mp-{size:g}"))
            for size in sorted(scaling.megapixels)
            if size * 1e6 < image_pixels(source)
        ]
        for source in largest(sources, scaling.photos)
    ]


def scaling_tasks(study: Study, sources: list[str]) -> list[list[Task]]:
    """One list per codec and photo, from the smallest picture to the largest."""
    assert study.scaling
    photos = _sizes(study.scaling, sources)
    found = []
    for s in study.encoders:
        if s.role == "usual":
            base = Task(s.codec, s.name, s.role, "", "", "", s.usual.settings.params())
            found += [
                [replace(base, label=n, input_path=p, source_path=p) for n, p in sizes]
                for sizes in photos
            ]
    for given in study.inputs:
        made_by = given.made_by
        if made_by.lossless and any(
            i.made_by.format == made_by.format and not i.made_by.lossless
            for i in study.inputs
        ):
            continue  # the lossy files are the common ones
        for name in study.decoders:
            if CODECS[name].format == made_by.format:
                base = Task(CODECS[name], name, "usual", "", "", "")
                found += [
                    [
                        replace(
                            base,
                            label=label,
                            input_path=encode_input(made_by, made_by.usual, picture),
                            source_path=picture,
                        )
                        for label, picture in sizes
                    ]
                    for sizes in photos
                ]
    return found


def run_scaling(
    study: Study, sources: list[str], folder: Path, core: int | None
) -> None:
    ladders = scaling_tasks(study, sources)
    seconds: dict[str, float] = {}
    for ladder in ladders:
        for task in ladder:
            try:
                seconds[task.name] = probe(task, study.limit_s)
            except TooSlow:
                break  # larger ones would only take longer
    tasks = [t for ladder in ladders for t in ladder if t.name in seconds]
    _report(folder, time_tasks(tasks, seconds, folder, most=10, core=core))


def fit(megapixels: list[float], seconds: list[float]) -> tuple[float, float]:
    """``k`` and ``c`` of ``seconds = c * megapixels^k``."""
    k, log_c = np.polyfit(np.log(megapixels), np.log(seconds), 1)
    return float(k), float(np.exp(log_c))


def _report(folder: Path, timed: list[dict[str, Any]]) -> None:
    """``summary.md``, and a chart per format and operation."""
    groups: dict[tuple, dict[str, list]] = defaultdict(lambda: defaultdict(list))
    for t in timed:
        groups[t["format"], t["type"]][t["series"]].append((t["megapixels"], t["mean"]))
    lines = [
        "# Time against size\n",
        "`time = c * pixels^k` at the usual setting, on one thread. "
        "Up to 1, time grows no faster than the photo.\n",
        "| Format | Operation | Codec | k | ms at the largest size |",
        "|---|---|---|---|---|",
    ]
    for (format, operation), codecs in sorted(groups.items()):
        figure, axes = plt.subplots(figsize=(7, 5))
        for name, points in sorted(codecs.items()):
            points.sort()
            sizes, seconds = [p[0] for p in points], [p[1] for p in points]
            ms = [1000 * s for s in seconds]
            k = "–"
            if len(set(sizes)) > 1:
                k = f"{fit(sizes, seconds)[0]:.2f}"
            axes.plot(sizes, ms, "o-", label=f"{name} (k = {k})")
            lines.append(f"| {format} | {operation} | {name} | {k} | {ms[-1]:.4g} |")
        axes.set(xscale="log", yscale="log", xlabel="Megapixels", ylabel="ms")
        axes.set_title(f"{format} {operation}")
        axes.grid(True, which="both", ls=":", alpha=0.4)
        axes.legend(fontsize=8)
        figure.savefig(os.path.join(folder, f"{format}-{operation}.svg"))
        plt.close(figure)
    (folder / "summary.md").write_text("\n".join(lines) + "\n")
