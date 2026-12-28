"""Which of the measured settings are timed."""

import pytest

from bench_lib.catalog.model import BenchmarkType, ImageFormat
from bench_lib.catalog.references import LOSSLESS_REFERENCE_ENCODERS, REFERENCE_ENCODERS
from bench_lib.catalog.registry import IMPLEMENTATIONS
from bench_lib.catalog.schemas import schema_for
from bench_lib.execution.sweep import _encoder_points
from bench_lib.execution.task import BenchmarkTask
from bench_lib.execution.timing import _select_timing_tasks


def _decode_tasks(fmt):
    decoder = next(
        i for i in IMPLEMENTATIONS if i.format == fmt and i.type == BenchmarkType.DECODE
    )
    references = [
        r[fmt] for r in (REFERENCE_ENCODERS, LOSSLESS_REFERENCE_ENCODERS) if fmt in r
    ]
    return [
        BenchmarkTask(
            impl=decoder,
            params={},
            label=label,
            input_path=f"a.{label}",
            source_path="a.ppm",
            iterations=1,
            warmup=0,
            threads=1,
            discard_output=True,
            measure_memory=False,
            pin_cores=False,
        )
        for name in references
        for _, label in _encoder_points(schema_for(name), 3)
    ]


@pytest.mark.parametrize(
    ("fmt", "expected"),
    [
        (ImageFormat.JPEG, {"quality-80"}),
        (ImageFormat.PNG, {"compression-6"}),
        (ImageFormat.JXL, {"distance-1.0", "effort-7"}),
    ],
)
def test_decoders_are_timed_on_files_people_would_make(fmt, expected):
    tasks = _decode_tasks(fmt)
    assert len(tasks) > len(expected)
    assert {t.label for t in _select_timing_tasks(tasks, "anchor")} == expected


def test_every_swept_encoder_is_measured_at_its_usual_setting():
    for impl in IMPLEMENTATIONS:
        schema = schema_for(impl.name)
        if schema.quality_axis is None:
            continue
        usual = schema.perf_preset[schema.quality_axis]
        for steps in (1, 2, 4, None):
            measured = [
                p[schema.quality_axis] for p, _ in _encoder_points(schema, steps)
            ]
            assert usual in measured, impl.name
            assert len(measured) == len(set(measured))
