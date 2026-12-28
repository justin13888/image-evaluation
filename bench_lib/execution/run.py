"""A whole run, from options to a finished run directory."""

import datetime
import hashlib
import json
import os
import sys
from typing import Dict, Optional

from colorama import Fore, Style

from bench_lib.catalog.schemas import schema_for
from bench_lib.datasets import registry
from bench_lib.execution.build import build_projects
from bench_lib.execution.effort import (
    build_effort_tasks,
    prepare_effort_images,
    write_effort_outputs,
)
from bench_lib.execution.manifest import base_manifest, dataset_manifest
from bench_lib.execution.rundir import RunDir, in_shard, index_tasks, parse_shard
from bench_lib.execution.scaling import (
    SCALING_HYPERFINE_FLAGS,
    SCALING_LADDER_MP,
    build_scaling_tasks,
    generate_ladder,
    select_scaling_sources,
    write_scaling_outputs,
)
from bench_lib.execution.score import generate_metrics
from bench_lib.execution.sweep import build_sweep
from bench_lib.execution.system_info import get_git_info, get_system_info
from bench_lib.execution.task import BenchList, BenchmarkMetrics, BenchmarkTask
from bench_lib.execution.timing import (
    require_hyperfine,
    run_hyperfine_tasks,
    run_timing_overlay,
)
from bench_lib.execution.workers import (
    affinity_manifest,
    affinity_plan,
    resolve_jobs,
)
from bench_lib.imageprep import file_digest, image_pixels, set_codec_timeout
from bench_lib.study.options import RunArgs
from bench_lib.toolchain import cpu_target


def _new_result_dir() -> str:
    """Create and return a fresh timestamped results directory."""
    os.makedirs("results", exist_ok=True)
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    result_dir = f"results/{timestamp}"
    os.makedirs(result_dir, exist_ok=True)
    return result_dir


def _run_metric_pass(
    args: RunArgs, tasks: BenchList, run: RunDir, shard: tuple[int, int]
) -> Optional[list[str]]:
    """Quality + relative-timing pass over every scorable task (null skipped).

    Runs each task once (encoders: IQA vs source; decoders: PSNR vs the golden
    decoder) and records its single-pass wall-clock as a relative time. Writes metrics.json and a manifest.

    Runs only what this shard owns and has not finished yet, saving every row as
    it completes. Returns the names of runs that failed, or None if other shards
    still have work to do."""
    result_dir = os.path.join(run.path, "quality")
    os.makedirs(result_dir, exist_ok=True)
    print("=" * 70)
    print("QUALITY SWEEP (metric pass)")
    print("=" * 70)

    metric_tasks = [t for t in tasks if t.impl.format is not None]
    if not metric_tasks:
        print("\nError: No scorable benchmarks to run!")
        sys.exit(1)

    # Record which quality-axis values each impl actually swept (for the
    # reproducibility manifest and downstream rate-distortion plots).
    sweeps: Dict[str, list[str]] = {}
    for task in metric_tasks:
        sweeps.setdefault(task.impl.name, [])
        axis = schema_for(task.impl.name).quality_axis
        value = task.params.get(axis, "") if axis else ""
        if value and value not in sweeps[task.impl.name]:
            sweeps[task.impl.name].append(value)

    indexed = index_tasks(metric_tasks)
    run.agree_on_plan(_plan(args, indexed))
    mine = {i: t for i, t in run.unfinished(indexed).items() if in_shard(i, shard)}
    largest = max(image_pixels(t.source_path) for t in metric_tasks)
    max_workers = resolve_jobs(args.jobs, len(mine), largest)
    plan = affinity_plan(args.pin_cores)
    pin_cpus = plan.pool if plan else None

    manifest = {
        **base_manifest(),
        "benchmark_config": {
            "suite": "quality",
            **dataset_manifest(args),
            "formats": args.formats,
            "mode": args.mode,
            "quality_steps": args.quality_steps,
            "quality_sweeps": sweeps,
            "quick": args.quick,
            "jobs": max_workers,
            **affinity_manifest(plan),
        },
    }
    with open(f"{result_dir}/manifest.json", "w") as f:
        json.dump(manifest, f, indent=2)
    print(f"\n✓ Manifest written to {result_dir}/manifest.json")
    total = len(indexed)
    print(f"\n✓ {total} measurement(s) in the sweep, {len(mine)} to do here\n")

    if mine:
        ids = {id(task): identifier for identifier, task in mine.items()}
        with run.writer(shard) as rows:

            def save(task: BenchmarkTask, metric: BenchmarkMetrics) -> None:
                rows.write(json.dumps({"task_id": ids[id(task)], **metric}) + "\n")

            generate_metrics(
                list(mine.values()),
                result_dir,
                max_workers,
                args.keep_temp,
                pin_cpus=pin_cpus,
                on_row=save,
            )

    rows_by_id = run.rows()
    if indexed.keys() - rows_by_id.keys():
        return None
    # Sweep order, so the merged file does not depend on who finished first.
    metrics = [rows_by_id[i] for i in indexed]
    metrics_path = f"{result_dir}/metrics.json"
    with open(metrics_path, "w") as f:
        json.dump(metrics, f, indent=2)
    print(f"\n✓ Metrics saved to {metrics_path}")

    return [m["name"] for m in metrics if m["error"] is not None]


def _plan(args: RunArgs, indexed: Dict[str, BenchmarkTask]) -> Dict[str, object]:
    """What every process working on one run must have in common."""
    ids = hashlib.sha256("".join(sorted(indexed)).encode()).hexdigest()
    binaries = {t.impl.bin: file_digest(t.impl.bin) for t in indexed.values()}
    return {
        "measurements": len(indexed),
        "sweep": ids,
        "dataset": args.dataset,
        "commit": get_git_info().get("commit"),
        "binaries": binaries,
        "cpu": get_system_info()["cpu"],
    }


def _run_scaling_suite(args: RunArgs, bundle_dir: str) -> bool:
    """Time encode/decode vs pixel count on a downscaled resolution ladder and
    write the ``scaling/`` suite (per-(format, op) log-log charts + a summary with
    a fitted exponent per codec). Returns True iff it produced output.

    Single-threaded by design (see ``scaling``): the question is how cost grows
    with pixels, isolated from parallel-scaling efficiency. Reuses the shared
    hyperfine driver with lighter run counts (a slope only needs a rough mean)."""
    print("=" * 70)
    print("SCALING SUITE (time vs pixel count)")
    print("=" * 70)

    sources = select_scaling_sources(registry.files(args.dataset), args.scaling_images)
    if not sources:
        print("\nNo source images available for the scaling suite; skipping.")
        return False
    ladder = args.scaling_ladder or SCALING_LADDER_MP
    rungs = generate_ladder(sources, ladder)
    if not rungs:
        print("\nNo downscaled rungs generated (sources too small?); skipping.")
        return False
    tasks, pixels_by_basename = build_scaling_tasks(args.formats, rungs)
    if not tasks:
        print("\nNo scaling tasks to run (binaries missing?); skipping.")
        return False

    # Single-threaded, hyperfine-timed → a performance-critical measurement: pin
    # every rung to the one dedicated core, like the rigorous overlay's t1 mode.
    plan = affinity_plan(args.pin_cores)
    if plan:
        tasks = [t.model_copy(update={"pin_cpu": str(plan.timing_core)}) for t in tasks]

    scal_dir = os.path.join(bundle_dir, "scaling")
    os.makedirs(scal_dir, exist_ok=True)
    manifest = {
        **base_manifest(),
        "benchmark_config": {
            "suite": "scaling",
            **dataset_manifest(args),
            "formats": args.formats,
            "scaling_images": len(sources),
            "ladder_mp": ladder,
            "rungs": len(rungs),
            "threads": 1,
            **affinity_manifest(plan),
        },
    }
    with open(f"{scal_dir}/manifest.json", "w") as f:
        json.dump(manifest, f, indent=2)
    print(f"\n✓ {len(tasks)} scaling benchmark(s) across {len(rungs)} ladder rung(s)\n")

    # Quick/demo: a single timed run per rung (skip statistical significance) to
    # match the rest of the quick path — the log-log slope is only indicative here.
    scaling_flags = (
        ["--warmup", "0", "--min-runs", "1", "--max-runs", "1"]
        if args.quick
        else list(SCALING_HYPERFINE_FLAGS)
    )
    raw = run_hyperfine_tasks(tasks, scal_dir, scaling_flags, args.debug)
    write_scaling_outputs(scal_dir, raw, pixels_by_basename)
    return True


def _run_effort_suite(args: RunArgs, bundle_dir: str) -> bool:
    """Sweep each lossy codec's pinned effort/speed knob at fixed quality and write
    the ``effort/`` suite (time / bpp / SSIMULACRA2 vs effort charts + a summary).
    Reuses ``generate_metrics`` for the encode→decode→score pipeline, on a ~1 MP
    downscale of a few sources so the high-effort end stays affordable. Returns
    True iff it produced output."""
    print("=" * 70)
    print("EFFORT / SPEED SUITE (time vs quality vs size)")
    print("=" * 70)

    sources = select_scaling_sources(registry.files(args.dataset), args.effort_images)
    image_ppms = prepare_effort_images(sources)
    if not image_ppms:
        print("\nNo images available for the effort suite; skipping.")
        return False
    tasks = build_effort_tasks(args.formats, image_ppms)
    if not tasks:
        print("\nNo effort-swept codecs built for these formats; skipping.")
        return False

    eff_dir = os.path.join(bundle_dir, "effort")
    os.makedirs(eff_dir, exist_ok=True)
    plan = affinity_plan(args.pin_cores)
    manifest = {
        **base_manifest(),
        "benchmark_config": {
            "suite": "effort",
            **dataset_manifest(args),
            "formats": args.formats,
            "effort_images": len(image_ppms),
            "effort_mp": 1.0,
            **affinity_manifest(plan),
        },
    }
    with open(f"{eff_dir}/manifest.json", "w") as f:
        json.dump(manifest, f, indent=2)
    print(f"\n✓ {len(tasks)} effort benchmark(s)\n")

    max_workers = resolve_jobs(args.jobs, len(tasks))
    metrics = generate_metrics(
        tasks,
        eff_dir,
        max_workers,
        args.keep_temp,
        pin_cpus=(plan.pool if plan else None),
    )
    with open(f"{eff_dir}/metrics.json", "w") as f:
        json.dump(metrics, f, indent=2)
    write_effort_outputs(eff_dir, metrics)
    return True


def run_sweep(args: RunArgs) -> None:
    """Run the unified sweep into a fresh bundle.

    Always runs the metric pass (quality + a one-pass relative time for every
    operating point). When ``--perf`` is not ``off``, layers a rigorous hyperfine
    timing overlay on the selected subset (each impl's preset point for ``anchor``,
    every point for ``all``). Both halves cover the *same*
    operating-point sweep, so quality and performance are reported together."""
    # Share the ceiling with every module that spawns a codec (runner, scaling,
    # effort, imageprep) before any task runs.
    set_codec_timeout(args.codec_timeout)

    if cpu_target() != "native":
        raise ValueError("BENCH_CPU is set: codecs must be built for this machine")

    shard = parse_shard(args.shard)
    # Before the long quality pass, not after it. A shard never times anything.
    if shard[1] == 1 and (args.perf != "off" or args.scaling):
        require_hyperfine()

    if not args.skip_build:
        build_projects(args.formats)
    else:
        print("Skipping build step (--skip-build)...")

    if shard[1] > 1 and not args.output:
        raise ValueError("--shard needs --output, so all parts share a directory")
    bundle = args.output or _new_result_dir()
    run = RunDir(bundle)

    tasks: BenchList = []
    for fmt in args.formats:
        tasks += build_sweep(fmt, args.dataset, args)
    if not tasks:
        print("\nError: No benchmarks to run!")
        sys.exit(1)

    # 1. Metric pass (always): quality + relative timing for every scorable task.
    qual_dir = os.path.join(bundle, "quality")
    failures = _run_metric_pass(args, tasks, run, shard)
    if failures is None:
        print(f"\n✓ This part is done; {bundle} still waits for others. When all")
        print("  are finished, run the same command without --shard to combine them.")
        return
    if shard[1] > 1:
        # Timing needs a machine to itself, so it is never part of a shard.
        print("\n✓ Every part is done. Run this without --shard to finish.")
        return
    if failures:
        _abort_on_quality_failures(failures, bundle)
    suites = ["quality"]

    # 2. Rigorous timing overlay (optional, secondary).
    if args.perf != "off":
        perf_dir = os.path.join(bundle, "performance")
        os.makedirs(perf_dir, exist_ok=True)
        with open(os.path.join(qual_dir, "metrics.json")) as f:
            seconds = {m["name"]: m["time_s"] for m in json.load(f)}
        # The null baselines are not scored, so they have no time yet. They are
        # the fastest of all.
        seconds |= {t.name(): 0.0 for t in tasks if t.impl.format is None}
        run_timing_overlay(args, tasks, perf_dir, seconds)
        suites.append("performance")

    # 3. Scaling suite (optional): encode/decode time vs pixel count on a
    # downscaled ladder, characterizing each codec's scaling exponent.
    if args.scaling and _run_scaling_suite(args, bundle):
        suites.append("scaling")

    # 4. Effort/speed suite (optional): the time/size/quality tradeoff across each
    # lossy codec's pinned effort knob (AVIF speed, JXL effort, WebP method).
    if args.effort and _run_effort_suite(args, bundle):
        suites.append("effort")

    _finalize_bundle(bundle, suites)


def _finalize_bundle(bundle_dir: str, suites: list[str]):
    """Write the top-level manifest and say how to look at the results."""
    manifest = {**base_manifest(), "bundle": True, "suites": suites}
    with open(os.path.join(bundle_dir, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=2)
    print(f"\n✓ Results saved to {bundle_dir}")
    print(f"  Tables: ./bench table {bundle_dir}")
    print(f"  Charts: mise run site-dev {bundle_dir}")
    for suite in ("scaling", "effort"):
        if suite in suites:
            print(f"  {suite.title()}: {bundle_dir}/{suite}/summary.md")


def _abort_on_quality_failures(failures: list[str], bundle: str):
    """Print which quality runs failed and exit non-zero. Called instead of
    finalizing the bundle when the rate-distortion sweep has holes."""
    print(f"\n{Fore.RED}{'=' * 70}")
    print(f"QUALITY SUITE FAILED — {len(failures)} run(s) errored")
    print(f"{'=' * 70}{Style.RESET_ALL}")
    print(
        "\nThe rate-distortion sweep is incomplete, so the run is not "
        "finished. Raw measurements (including error rows) were kept at:"
    )
    print(f"  {bundle}/quality/metrics.json\n")
    print("Failed run(s):")
    for name in failures:
        print(f"  {Fore.RED}✗{Style.RESET_ALL} {name}")
    print()
    sys.exit(1)
