"""Careful timing with hyperfine, and peak memory."""

import csv
import errno
import json
import math
import os
import subprocess
import sys
from typing import Dict

from bench_lib.catalog.model import BenchmarkType
from bench_lib.catalog.references import LOSSLESS_REFERENCE_ENCODERS, REFERENCE_ENCODERS
from bench_lib.catalog.schemas import quality_label, schema_for
from bench_lib.execution.manifest import base_manifest, dataset_manifest
from bench_lib.execution.scaling import select_representative_sources
from bench_lib.execution.sweep import usual_label
from bench_lib.execution.task import BenchList
from bench_lib.execution.workers import affinity_manifest, affinity_plan
from bench_lib.imageprep import codec_timeout
from bench_lib.study.options import PerfMode, RunArgs


def measure_memory(result_dir: str, tasks: BenchList) -> None:
    """Peak memory of each task's process, running the codec once.

    The timed runs cannot supply it: they repeat the codec in one process, which
    can raise the peak by a third."""
    print("\nMeasuring peak memory")
    saved_path = f"{result_dir}/memory.jsonl"
    # Failed ones are tried again.
    done = {k: r for k, r in _saved(saved_path).items() if r["peak_rss_kb"]}
    part = f"{result_dir}/memory.part.json"
    for task in tasks:
        name = task.name()
        if name in done:
            continue
        once = task.model_copy(
            update={"iterations": 1, "warmup": 0, "pin_cpu": None, "pin_cores": False}
        )
        # A failed measurement is left blank, so it can never read as 0 KB.
        peak = None
        try:
            subprocess.run(
                ["hyperfine", "-N", "--runs", "1", "--export-json", part]
                + [once.cmd("/dev/null")],
                check=True,
                capture_output=True,
                timeout=codec_timeout(),
            )
            with open(part) as f:
                (result,) = json.load(f)["results"]
            peak = result["summary"]["memory_peak_resident"]["max"] / 1024
        except (subprocess.SubprocessError, OSError) as e:
            print(f"  Warning: no memory figure for {name}: {e}")
        done[name] = {"command": name, "peak_rss_kb": peak}
        with open(saved_path, "a") as f:
            f.write("\n" + json.dumps(done[name]))
    if os.path.exists(part):
        os.remove(part)
    with open(f"{result_dir}/memory.csv", "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["name", "peak_rss_kb"])
        writer.writerows([t.name(), done[t.name()]["peak_rss_kb"]] for t in tasks)


def _anchor_label(impl_name: str, tasks: BenchList) -> str:
    """The emitted operating-point label closest to this impl's perf preset.

    Chosen from the labels actually emitted for the impl, so it stays valid when
    ``--quality-steps`` / ``--quick`` subsample the sweep. Prefers an exact match
    on the preset's quality-axis value, else the numerically nearest swept value;
    falls back to the first label for single-point / null impls."""
    labels = list(dict.fromkeys(t.label for t in tasks))
    if not labels:
        return ""
    schema = schema_for(impl_name)
    axis = schema.quality_axis
    if axis is None or axis not in schema.perf_preset:
        return labels[0]
    target = schema.perf_preset[axis]
    exact = quality_label(axis, target)
    if exact in labels:
        return exact
    try:
        target_f = float(target)
    except ValueError:
        return labels[0]
    numeric: list[tuple[str, float]] = []
    for t in tasks:
        try:
            numeric.append((t.label, float(t.params[axis])))
        except KeyError, ValueError:
            continue
    if not numeric:
        return labels[0]
    return min(numeric, key=lambda lv: abs(lv[1] - target_f))[0]


def _lossless_endpoint_labels(impl_name: str, impl_tasks: BenchList) -> set[str]:
    """The min- and max-effort labels actually emitted for a swept lossless encoder.

    The lossless size-vs-effort report curve is anchored at these two extremes: timing them rigorously lets the report trust the curve's endpoints
    even when the interior points are single-pass. Ordered by the schema's declared
    low→high sweep and restricted to the labels still present after any
    ``--quality-steps`` subsampling. Empty for lossy or single-knob encoders (no
    effort axis)."""
    schema = schema_for(impl_name)
    if not (schema.lossless and schema.quality_axis):
        return set()
    emitted = {t.label for t in impl_tasks}
    ordered = [
        lbl
        for v in schema.quality_sweep
        if (lbl := quality_label(schema.quality_axis, v)) in emitted
    ]
    return {ordered[0], ordered[-1]} if ordered else set()


def _select_timing_tasks(tasks: BenchList, perf: PerfMode) -> BenchList:
    """Subset of sweep tasks to time rigorously under hyperfine.

    ``all`` → every operating point. ``anchor`` → per implementation, the point
    nearest its perf preset (all images at that point), plus each lossless encoder's min/max
    effort endpoints so the report's size-vs-effort curve has statistically
    significant extremes. Null baselines (a single point) are always
    included."""
    if perf == "all":
        return list(tasks)
    by_impl: Dict[str, BenchList] = {}
    for t in tasks:
        by_impl.setdefault(t.impl.name, []).append(t)
    chosen: BenchList = []
    for name, impl_tasks in by_impl.items():
        first = impl_tasks[0].impl
        if first.type == BenchmarkType.DECODE and first.format:
            # Decoders have no settings; what they are given to decode matters.
            labels = {
                usual_label(schema_for(references[first.format]))
                for references in (REFERENCE_ENCODERS, LOSSLESS_REFERENCE_ENCODERS)
                if first.format in references
            }
        else:
            labels = {_anchor_label(name, impl_tasks)}
            labels |= _lossless_endpoint_labels(name, impl_tasks)
        chosen.extend(t for t in impl_tasks if t.label in labels)
    return chosen


def require_hyperfine() -> None:
    """Exit with a clear message unless ``hyperfine`` on PATH is a 2.x release.

    Every major version so far changed the JSON layout."""
    fix = "Run 'mise install' for the version pinned in mise.toml."
    try:
        found = subprocess.run(
            ["hyperfine", "--version"], capture_output=True, text=True
        )
    except FileNotFoundError:
        print(f"\nError: 'hyperfine' not found. {fix}")
        sys.exit(1)
    if found.returncode != 0:
        print(f"\nError: 'hyperfine --version' failed. {fix}\n{found.stderr.strip()}")
        sys.exit(1)
    version = found.stdout.strip()
    if not version.startswith("hyperfine 2."):
        print(f"\nError: hyperfine 2.x is needed, found '{version}'. {fix}")
        sys.exit(1)


def _run_hyperfine_chunk(
    chunk: list, base_flags: list[str], export_path: str, debug: bool
) -> list:
    """Time one chunk of benchmarks under hyperfine and return its ``results`` list.

    The combined argv is sized to stay under ARG_MAX by the caller, but the byte
    estimate is conservative rather than exact. If ``execve`` still rejects it with
    E2BIG, the estimate undershot: bisect the chunk, time each half independently,
    and merge — so the safeguard degrades gracefully instead of crashing. A chunk
    that's already a single benchmark cannot be split further, so re-raise with a
    clear message in that case."""
    hyperfine_cmd = ["hyperfine", *base_flags, "--export-json", export_path]
    for task in chunk:
        hyperfine_cmd.extend(["--command-name", task.name()])
    hyperfine_cmd.extend([task.cmd("/dev/null") for task in chunk])
    if debug:
        hyperfine_cmd.append("--show-output")

    try:
        subprocess.run(hyperfine_cmd, check=True)
    except OSError as e:
        if e.errno != errno.E2BIG:
            raise
        if len(chunk) <= 1:
            print(
                "\nError: a single benchmark's command exceeds the OS argv limit "
                "(ARG_MAX); cannot split further"
            )
            sys.exit(1)
        # Estimate undershot ARG_MAX — bisect and time each half on its own.
        mid = len(chunk) // 2
        results: list = []
        for half_idx, half in enumerate((chunk[:mid], chunk[mid:])):
            half_path = f"{export_path}.h{half_idx}"
            results.extend(_run_hyperfine_chunk(half, base_flags, half_path, debug))
            os.remove(half_path)
        with open(export_path, "w") as f:
            json.dump({"results": results}, f)
        return results
    except subprocess.CalledProcessError:
        print("\nError: Benchmark execution failed")
        print(f"Test command: {' '.join(hyperfine_cmd)}")
        sys.exit(1)

    with open(export_path) as f:
        return [_flat_result(r) for r in json.load(f)["results"]]


def _flat_result(result: dict) -> dict:
    """The parts of a hyperfine result that are used here, in seconds."""
    wall = result["summary"]["time_wall_clock"]
    return {
        "command": result["name"],
        **{key: wall.get(key) for key in ("mean", "stddev", "median", "min", "max")},
        "user": result["summary"]["time_user"]["mean"],
        "system": result["summary"]["time_system"]["mean"],
        "times": [m["time_wall_clock"]["value"] for m in result["measurements"]],
    }


def _per_operation(result: dict, passes: int) -> dict:
    """Convert one hyperfine result from process time to time per operation.

    hyperfine times the whole process, which runs the codec ``passes`` times
    (warmup + iterations). Process start-up and the one input read stay in the
    figure, spread over the passes; the null baseline shows how large they are."""
    if passes < 1:
        raise ValueError(f"a timed task must run at least once, got {passes} passes")
    out = {**result, "passes": passes}
    for key in ("mean", "stddev", "median", "user", "system", "min", "max"):
        if isinstance(out.get(key), (int, float)):
            out[key] = out[key] / passes
    out["times"] = [t / passes for t in out.get("times") or []]
    return out


def run_hyperfine_tasks(
    timing: BenchList, result_dir: str, base_flags: list[str], debug: bool
) -> str:
    """Time fully-configured tasks under hyperfine; return the merged ``raw.json``
    path written in ``result_dir``. Times in it are per operation.

    Each task must already carry its real threads/iterations/warmup + discard
    policy (so ``cmd()``/``name()`` reflect the timed run). hyperfine takes every
    benchmark as positional argv, so a large sweep over a dataset with long file
    paths (e.g. clic2025's 64-hex-hash names) can blow past the OS argv limit
    (ARG_MAX) in a single invocation (Errno 7, E2BIG). Split the benchmarks into
    chunks whose combined argv stays well under the limit, run hyperfine per
    chunk, and merge the per-chunk JSON. Each benchmark is timed independently and
    the summary recomputes relative speed from the absolute per-benchmark stats,
    so chunking does not affect the results. Shared by the performance overlay and
    the scaling suite."""
    require_hyperfine()
    json_output = f"{result_dir}/raw.json"
    ARGV_BUDGET = 128_000  # bytes; conservative vs ARG_MAX (>=256 KiB everywhere)
    chunks: list[list] = []
    current: list = []
    current_len = 0
    for task in timing:
        # Each task contributes three argv entries: --command-name, the name, and
        # the command string (+ a little slack for separators/quoting).
        cost = len(task.name()) + len(task.cmd("/dev/null")) + 24
        if current and current_len + cost > ARGV_BUDGET:
            chunks.append(current)
            current, current_len = [], 0
        current.append(task)
        current_len += cost
    if current:
        chunks.append(current)

    if len(chunks) > 1:
        print(f"Splitting into {len(chunks)} hyperfine runs to stay under ARG_MAX\n")

    merged_results: list = []
    for idx, chunk in enumerate(chunks):
        part_path = f"{result_dir}/raw.part{idx}.json"
        results = _run_hyperfine_chunk(chunk, base_flags, part_path, debug)
        os.remove(part_path)
        # hyperfine reports results in argv order, one per task.
        merged_results.extend(
            _per_operation(result, task.iterations + task.warmup)
            for task, result in zip(chunk, results, strict=True)
        )

    with open(json_output, "w") as f:
        json.dump({"results": merged_results}, f, indent=2)
    return json_output


def _repeats(seconds: float, most: int) -> tuple[int, int, list[str]]:
    """Passes per process, warm-up passes, and hyperfine flags for one task.

    Process start-up is a few milliseconds, so fast codecs need many passes to
    hide it. A codec that runs for seconds does not, and repeating it 150 times
    would take hours without making the answer better."""
    passes = max(1, min(most, math.ceil(0.5 / max(seconds, 1e-3))))
    warmup = 2 if passes > 2 else 0
    if seconds < 1:
        return passes, warmup, ["--warmup", "1", "--runs", "10"]
    if seconds < 10:
        return passes, warmup, ["--warmup", "1", "--runs", "5"]
    # Two are the fewest that still show whether a timing is stable.
    runs = "3" if seconds < 60 else "2"
    return passes, warmup, ["--warmup", "0", "--runs", runs]


def _saved(path: str) -> Dict[str, dict]:
    """Finished measurements by name. A line cut off by a crash is ignored."""
    done: Dict[str, dict] = {}
    if os.path.exists(path):
        with open(path) as f:
            for line in f:
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    continue
                done[row["command"]] = row
    return done


def _time_by_cost(
    timing: BenchList,
    seconds: Dict[str, float],
    most: int,
    result_dir: str,
    debug: bool,
) -> str:
    """Time each task, saving it at once so an interrupted run can continue.

    Returns the raw.json path, with results in task order."""
    require_hyperfine()
    saved_path = os.path.join(result_dir, "times.jsonl")
    done = _saved(saved_path)
    names = [task.name() for task in timing]
    # The quality pass ran every task once.
    known = {name: seconds[name] for name in names}
    # Slowest last, so that stopping early loses the least.
    left = sorted(
        (task for task in timing if task.name() not in done),
        key=lambda task: known[task.name()],
    )
    if done:
        print(f"{len(timing) - len(left)} of {len(timing)} timings already done\n")
    with open(saved_path, "a", buffering=1) as saved:
        # After a crash the last line may lack its line break.
        if done:
            saved.write("\n")
        for task in left:
            passes, warmup, flags = _repeats(known[task.name()], most)
            task = task.model_copy(update={"iterations": passes, "warmup": warmup})
            part = os.path.join(result_dir, "part.json")
            (result,) = _run_hyperfine_chunk([task], flags, part, debug)
            os.remove(part)
            result = _per_operation(result, passes + warmup)
            done[task.name()] = result
            saved.write(json.dumps(result) + "\n")
    path = os.path.join(result_dir, "raw.json")
    with open(path, "w") as f:
        json.dump({"results": [done[name] for name in names]}, f, indent=2)
    return path


def run_timing_overlay(
    args: RunArgs, tasks: BenchList, result_dir: str, seconds: Dict[str, float]
) -> None:
    """Rigorous (hyperfine) timing overlay over the selected subset of the sweep.

    Always compute-only (``--discard``): discarding output removes filesystem-write
    variance as a confound. ``--perf anchor`` times each impl's preset
    point plus each lossless encoder's min/max effort endpoints;
    ``--perf all`` times every operating point. Everything runs on one thread:
    docs/codecs.md lists the codecs that could use more. Writes raw.json, a
    manifest, and the timing summary into `result_dir`."""
    selected = _select_timing_tasks(tasks, args.perf)

    # Bound the overlay to a representative image subset (keeps a full clic2025 run
    # tractable). Timing is content-light at fixed resolution and is a secondary
    # axis, so a few images stay statistically significant while cutting cost; the
    # quality sweep still covers every image. ``--perf-images 0`` → all images.
    if args.perf_images and args.perf_images > 0:
        distinct = list(dict.fromkeys(t.source_path for t in selected))
        keep = set(select_representative_sources(distinct, args.perf_images))
        if keep:
            selected = [t for t in selected if t.source_path in keep]
    perf_image_count = len({t.source_path for t in selected})

    # hyperfine runs one command at a time, so nothing else uses the pinned core.
    plan = affinity_plan(args.pin_cores)
    pin = str(plan.timing_core) if plan else None
    timing: BenchList = [
        task.model_copy(
            update={
                "iterations": args.iterations,
                "discard_output": True,
                "measure_memory": args.measure_memory,
                "pin_cores": args.pin_cores,
                "pin_cpu": pin,
            }
        )
        for task in selected
    ]

    print("=" * 70)
    print("PERFORMANCE OVERLAY (rigorous timing)")
    print("=" * 70)

    manifest = {
        **base_manifest(),
        "benchmark_config": {
            "suite": "performance",
            **dataset_manifest(args),
            "formats": args.formats,
            "mode": args.mode,
            "perf": args.perf,
            "perf_images": args.perf_images,
            "perf_image_count": perf_image_count,
            "discard_output": True,
            "iterations": args.iterations,
            "quick": args.quick,
            **affinity_manifest(plan),
        },
    }
    with open(f"{result_dir}/manifest.json", "w") as f:
        json.dump(manifest, f, indent=2)
    print(f"\n✓ Manifest written to {result_dir}/manifest.json")

    if not timing:
        print("\nNo timing tasks selected; skipping rigorous timing.")
        return

    print(f"\n✓ {len(timing)} timing benchmark(s) ready to run\n")

    _time_by_cost(timing, seconds, args.iterations, result_dir, args.debug)

    if args.measure_memory:
        measure_memory(result_dir, timing)
