"""What a run directory records about the machine, the code and the photos."""

from bench_lib.datasets import registry
from bench_lib.execution.system_info import (
    detect_mimalloc_version,
    get_compiler_versions,
    get_git_info,
    get_library_versions,
    get_system_info,
    get_timing_conditions,
)
from bench_lib.study.options import RunArgs


def base_manifest() -> dict:
    """System/compiler/library/allocator metadata shared by both suites."""
    return {
        **get_system_info(),
        "git": get_git_info(),
        "compiler": get_compiler_versions(),
        "timing_conditions": get_timing_conditions(),
        "libraries": get_library_versions(),
        "allocator": f"mimalloc {detect_mimalloc_version()}",
    }


def dataset_manifest(args: RunArgs) -> dict:
    """Dataset provenance for the run's benchmark_config: the id, its human
    description, the canonical homepage (None for generated datasets), and the
    sample cap. Lets the report describe *what* was benchmarked and link to it
    without re-importing the dataset registry."""
    dataset = registry.get(args.dataset)
    return {
        "dataset": args.dataset,
        "dataset_description": dataset.description,
        "dataset_homepage": dataset.manifest.homepage,
        "dataset_license": dataset.manifest.license,
        "dataset_content": dataset.manifest.content,
        "publish_images": dataset.manifest.publish_images,
        "image_facets": dataset.facets(),
        "processing": dataset.processing,
        "sample": args.sample,
    }
