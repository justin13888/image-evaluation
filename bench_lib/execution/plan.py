"""Turns a study into a list of measurements."""

from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

from bench_lib.catalog.model import EXTENSIONS, Codec, Operation
from bench_lib.catalog.references import REFERENCE_DECODERS
from bench_lib.catalog.registry import CODECS, NULL_CODECS
from bench_lib.datasets import registry
from bench_lib.execution.task import Task
from bench_lib.execution.workers import resolve_jobs
from bench_lib.imageprep import cached_encode, cached_ppm, file_digest, image_pixels
from bench_lib.study.model import Inputs, Point, Series, Study


def codecs_of(study: Study) -> list[Codec]:
    """Every codec a study needs, also the ones that only make or check files."""
    used = [*study.encoders, *(i.made_by for i in study.inputs)]
    used += study.effort.series if study.effort else ()
    names = {s.settings.codec for s in used} | set(study.decoders)
    names |= {s.scored_by for s in used if s.scored_by}
    names |= {REFERENCE_DECODERS[format] for format in study.formats}
    if study.timing:
        names |= {codec.name for codec in NULL_CODECS}
    return [codec for name, codec in CODECS.items() if name in names]


def in_parallel[A, B](work: Callable[[A], B], items: Iterable[A]) -> list[B]:
    """In order. For preparing files, which is never timed."""
    items = list(items)
    with ThreadPoolExecutor(resolve_jobs(None, len(items) or 1)) as pool:
        return list(pool.map(work, items))


def as_ppm(source: str) -> str:
    return source if source.endswith(".ppm") else cached_ppm(source)


def spread(sources: list[str], count: int | None) -> list[str]:
    """``count`` photos from the smallest to the largest, evenly spaced."""
    ordered = sorted(sources, key=lambda path: (image_pixels(path), path))
    if count is None or count >= len(ordered):
        return ordered
    if count == 1:
        return [ordered[len(ordered) // 2]]
    last = len(ordered) - 1
    return [ordered[round(i * last / (count - 1))] for i in range(count)]


def encoder_tasks(series: Iterable[Series], photos: list[str]) -> list[Task]:
    """Each series on each photo. ``series`` lists easier ones before harder ones."""
    tasks: list[Task] = []
    names: dict[tuple[str, str, str], str] = {}
    roots: dict[str, str] = {}
    for s in series:
        roots[s.name] = roots[s.harder_than] if s.harder_than else s.name
        points = s.points
        ends = {points[0].label, points[-1].label} if s.lossless else set()
        for photo in photos:
            before: str | None = None
            for point in points:
                easier = before, names.get((s.harder_than or "", point.label, photo))
                task = Task(
                    codec=s.codec,
                    series=s.name,
                    role=s.role,
                    label=point.label,
                    params=point.settings.params(),
                    input_path=photo,
                    source_path=photo,
                    lossless=s.lossless,
                    timed=point.label in ends | {s.usual.label},
                    scored_by=s.scored_by,
                    unit=f"{roots[s.name]} {file_digest(photo)}",
                    easier=tuple(name for name in easier if name),
                )
                before = names[s.name, point.label, photo] = task.name
                tasks.append(task)
    return tasks


def encode_input(made_by: Series, point: Point, photo: str) -> str:
    """A file for the decoders, made once and kept."""
    name = f"{Path(photo).stem}.{point.label}.{EXTENSIONS[made_by.format]}"
    return cached_encode(made_by.codec.program, photo, point.settings.params(), name)


def _decoder_tasks(study: Study, given: Inputs, photos: list[str]) -> list[Task]:
    made_by = given.made_by
    decoders = [
        codec
        for name in study.decoders
        if (codec := CODECS[name]).format == made_by.format
        and (given.needs is None or given.needs in codec.accepts)
    ]
    tasks = []
    for point in made_by.points if decoders else ():
        files = in_parallel(lambda photo: encode_input(made_by, point, photo), photos)
        for codec in decoders:
            tasks += [
                Task(
                    codec=codec,
                    series=codec.name,
                    role="usual",
                    label=point.label,
                    input_path=file,
                    source_path=photo,
                    lossless=made_by.lossless,
                    timed=point.label == made_by.usual.label,
                    # Together, they decode the file with the reference only once.
                    unit=f"decode {file_digest(file)}",
                )
                for file, photo in zip(files, photos, strict=True)
            ]
    return tasks


def null_tasks(study: Study, photos: list[str]) -> list[Task]:
    """What the measuring itself costs. Only timed: there is nothing to score."""
    read = {}
    for given in study.inputs:
        read.setdefault(given.made_by.format, given.made_by)
    tasks = []
    for codec in NULL_CODECS:
        base = Task(codec, codec.name, "usual", "null", "", "", timed=True)
        for photo in photos:
            files = [photo]
            if codec.operation == Operation.DECODE:
                files = [encode_input(s, s.usual, photo) for s in read.values()]
            tasks += [replace(base, input_path=f, source_path=photo) for f in files]
    return tasks


def plan(study: Study) -> list[Task]:
    """Every measurement of quality and size."""
    photos = in_parallel(as_ppm, registry.files(study.dataset, sample=study.photos))
    tasks = encoder_tasks(study.encoders, photos)
    for given in study.inputs:
        tasks += _decoder_tasks(study, given, photos)
    if study.timing and study.timing.which == "all":
        tasks = [replace(task, timed=True) for task in tasks]
    return tasks
