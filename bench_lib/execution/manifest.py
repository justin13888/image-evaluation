"""What a run records about the machine, the code and the photos."""

from typing import Any

from bench_lib.catalog.registry import project_of
from bench_lib.datasets import registry
from bench_lib.execution.plan import codecs_of
from bench_lib.execution.rundir import CONTRACT
from bench_lib.execution.system_info import (
    get_compiler_versions,
    get_git_info,
    get_system_info,
    get_timing_conditions,
    get_tool_versions,
)
from bench_lib.execution.workers import AffinityPlan
from bench_lib.study.model import Study


def _libraries(study: Study) -> dict[str, str]:
    return {
        library.name: library.shown
        for codec in codecs_of(study)
        for library in project_of(codec.name).libraries
    }


def manifest(study: Study, jobs: int, cores: AffinityPlan | None) -> dict[str, Any]:
    dataset = registry.get(study.dataset)
    return {
        "contract": CONTRACT,
        **get_system_info(),
        "git": get_git_info(),
        "compilers": get_compiler_versions(),
        "conditions": get_timing_conditions(),
        "libraries": _libraries(study),
        "tools": get_tool_versions(),
        "jobs": jobs,
        "cores": {"pool": cores.pool, "timing": cores.timing_core} if cores else None,
        "dataset": {
            "name": study.dataset,
            "description": dataset.description,
            "homepage": dataset.manifest.homepage,
            "license": dataset.manifest.license,
            "content": dataset.manifest.content,
            "publish_images": dataset.manifest.publish_images,
            "photos": dataset.facets(),
            "processing": dataset.processing,
        },
    }
