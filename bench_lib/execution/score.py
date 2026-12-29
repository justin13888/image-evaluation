"""Runs each codec once and compares what comes out with what should."""

import json
import os
import queue
import re
import shutil
import subprocess
import tempfile
import threading
import time
from collections.abc import Callable, Generator, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from itertools import groupby
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from bench_lib.catalog.model import EXTENSIONS, Operation
from bench_lib.catalog.references import REFERENCE_DECODERS, decode_judged_on_planes
from bench_lib.catalog.registry import CODECS
from bench_lib.execution.task import Row, Task, typed
from bench_lib.execution.workers import pin_worker
from bench_lib.imageprep import REFERENCE_LIMIT_S, single_thread_env
from bench_lib.paths import PROJECT_ROOT

# Installed by build.install_iqa_cli.
IQA_CLI = os.path.join(PROJECT_ROOT, "target", "bin", "iqa-cli")
METRICS = ("ssimulacra2", "iw-ssim", "butteraugli", "psnr")
# What iqa-cli gives a picture compared with itself. PSNR is infinite.
IDENTICAL = {"ssimulacra2": 100.0, "iw_ssim": 1.0, "butteraugli": 0.0, "psnr": None}
# iqa-cli frees and claims the same large buffers over and over. Keeping them saves a
# fifth of its time and changes no score.
_KEEP_MEMORY = {"MALLOC_MMAP_MAX_": "0", "MALLOC_TRIM_THRESHOLD_": str(1 << 40)}

# Makes an AVIF decoder write its YCbCr planes instead of a PPM. Never used for timing.
PLANES = ("--param", "planes=true")


class TooSlow(Exception):
    """The codec under test did not finish in time."""


def _run(command: list[str], limit_s: float) -> float:
    """Seconds it took."""
    start = time.perf_counter()
    subprocess.run(
        command,
        check=True,
        capture_output=True,
        text=True,
        env=single_thread_env(),
        timeout=limit_s,
    )
    return time.perf_counter() - start


def probe(task: Task, limit_s: float) -> float:
    """Seconds one run takes, writing nothing."""
    try:
        return _run(task.command("/dev/null", discard=True), limit_s)
    except subprocess.TimeoutExpired:
        raise TooSlow(f"took over {limit_s:g} s") from None


def _reference_decode(task: Task, encoded: str, output: str, *extra: str) -> str:
    assert task.codec.format
    name = task.scored_by or REFERENCE_DECODERS[task.codec.format]
    decoder = Task(CODECS[name], name, "usual", "", encoded, encoded)
    _run(decoder.command(output, *extra), REFERENCE_LIMIT_S)
    return output


def _scores(reference: str, picture: str) -> dict[str, float | None]:
    """A missing score is an error, except PSNR, which is infinite if all is equal."""
    done = subprocess.run(
        [IQA_CLI, "--reference", reference, "--distorted", picture]
        + ["--metric", ",".join(METRICS), "--format", "json"],
        capture_output=True,
        text=True,
        check=True,
        env=single_thread_env() | _KEEP_MEMORY,
        timeout=REFERENCE_LIMIT_S,
    )
    data = json.loads(done.stdout)
    scores: dict[str, float | None] = {}
    for name in METRICS:
        value = data.get(name)
        if value is None and name != "psnr":
            raise RuntimeError(f"iqa-cli gave no {name} score")
        scores[name.replace("-", "_")] = None if value is None else float(value)
    return scores


def _pixels(path: str) -> np.ndarray:
    with Image.open(path) as image:
        return np.asarray(image.convert("RGB"))


def _compare_pixels(reference: str, picture: str) -> dict[str, Any]:
    wanted, got = _pixels(reference), _pixels(picture)
    if wanted.shape != got.shape:
        return {"bit_exact": False}
    difference = np.abs(wanted.astype(np.int16) - got)
    changed = int(np.count_nonzero(difference))
    return {
        "bit_exact": changed == 0,
        "bit_exact_diff_count": changed,
        "rgb_max_diff": int(difference.max()),
    }


def _read_planes(path: str) -> tuple[bytes, np.ndarray]:
    """Header and samples of a file written with ``PLANES``.

    See ``encode_ycbcr_planes`` in harness/cpp/avif_decode.hpp for its format."""
    header, _, samples = Path(path).read_bytes().partition(b"\n")
    fields = re.fullmatch(rb"YCBCR (\d+) (\d+) (\d+) (420|422|444|400)", header)
    if not fields:
        raise RuntimeError(f"{path} holds no YCbCr planes")
    width, height, depth = (int(v) for v in fields.groups()[:3])
    half_width, half_height = (width + 1) // 2, (height + 1) // 2
    chroma = {
        b"420": half_width * half_height,
        b"422": half_width * height,
        b"444": width * height,
        b"400": 0,
    }[fields[4]]
    if len(samples) != (width * height + 2 * chroma) * (2 if depth > 8 else 1):
        raise RuntimeError(f"{path} is truncated or has extra samples")
    return header, np.frombuffer(samples, "<u2" if depth > 8 else "u1")


def _compare_planes(reference: str, picture: str) -> dict[str, Any]:
    (wanted_header, wanted), (header, got) = map(_read_planes, (reference, picture))
    if header != wanted_header:  # another size, depth or subsampling
        return {"planes_exact": False}
    changed = int(np.count_nonzero(wanted != got))
    return {"planes_exact": changed == 0, "planes_diff_count": changed}


def _once(files: dict[tuple, str], key: tuple, make: Callable[[], str]) -> str:
    if key not in files:
        files[key] = make()
    return files[key]


class Machine:
    """Shared by the workers, or given to one of them alone.

    A codec can take several times longer while others run next to it, so nobody is
    called too slow for a time measured in company."""

    def __init__(self, workers: int) -> None:
        self.workers = workers
        self._change = threading.Condition()
        self._busy = 0
        self._wanting_alone = 0

    @contextmanager
    def shared(self) -> Generator[None]:
        with self._change:
            self._change.wait_for(lambda: not self._wanting_alone)
            self._busy += 1
        try:
            yield
        finally:
            with self._change:
                self._busy -= 1
                self._change.notify_all()

    @contextmanager
    def alone(self) -> Generator[None]:
        with self._change:
            self._wanting_alone += 1
            self._change.wait_for(lambda: not self._busy)
            self._busy += 1
        try:
            yield
        finally:
            with self._change:
                self._busy -= 1
                self._wanting_alone -= 1
                self._change.notify_all()


def _time_codec(
    task: Task, output: str, limit_s: float, machine: Machine, crowded: set[str]
) -> float:
    """Seconds taken. ``crowded`` holds the names that needed the machine alone, and
    grows: anything harder goes straight to that."""
    if not crowded & set(task.easier):
        try:
            with machine.shared():
                return _run(task.command(output), limit_s)
        except subprocess.TimeoutExpired:
            if machine.workers == 1:
                raise TooSlow(f"took over {limit_s:g} s") from None
    crowded.add(task.name)
    try:
        with machine.alone():
            return _run(task.command(output), limit_s)
    except subprocess.TimeoutExpired:
        raise TooSlow(f"took over {limit_s:g} s") from None


def _judge(
    task: Task,
    output: str,
    folder: str,
    golden: dict[tuple, str],
    shared: str,
    seconds: float,
) -> dict[str, Any]:
    """The result fields of a row. ``golden`` holds what the reference decoder made of
    the inputs of this unit; those files are in ``shared``."""
    assert task.codec.format
    encoding = task.codec.operation == Operation.ENCODE
    # A decoder gets the size of its input, so both are drawn on the same axis.
    size = os.path.getsize(output if encoding else task.input_path)
    if size == 0:
        raise RuntimeError("the encoded file is empty")
    with Image.open(task.source_path) as photo:
        width, height = photo.size
    result: dict[str, Any] = {
        "width": width,
        "height": height,
        "megapixels": width * height / 1e6,
        "filesize": size,
        "bpp": 8 * size / (width * height),
        "time_s": seconds,
    }

    def reference(kind: str, *extra: str) -> str:
        """The same for every decoder that is given this file."""
        path = os.path.join(shared, f"golden-{len(golden)}.{kind}")
        return _once(
            golden,
            (task.input_path, kind),
            lambda: _reference_decode(task, task.input_path, path, *extra),
        )

    # An encoder is judged by its photo, and so is a decoder whose input still holds
    # the exact photo. For any other input, only another decoder can say what is right.
    basis = "source" if encoding or task.lossless else "golden"
    picture = output
    if encoding:
        picture = _reference_decode(task, output, os.path.join(folder, "decoded.ppm"))
    wanted = task.source_path if basis == "source" else reference("ppm")
    if not encoding or task.lossless:
        result |= _compare_pixels(wanted, picture)
    # Scoring takes far longer than any codec, and here the answer is known.
    result |= IDENTICAL if result.get("bit_exact") else _scores(wanted, picture)

    if not encoding and decode_judged_on_planes(task.codec.format, basis):
        planes = os.path.join(folder, "output.planes")
        _run(task.command(planes, *PLANES), REFERENCE_LIMIT_S)
        result |= _compare_planes(reference("planes", *PLANES), planes)
    return result | {"metric_basis": basis}


def _row(task: Task, **values: Any) -> Row:
    blank = dict.fromkeys(Row.__annotations__)
    known = {
        "series": task.series,
        "role": task.role,
        "codec": task.codec.name,
        "format": task.codec.format,
        "type": task.codec.operation,
        "label": task.label,
        "settings": task.params,
        "lossless": task.lossless,
        "timed": task.timed,
        "input_path": task.input_path,
        "source_path": task.source_path,
        "slow": False,
    }
    return typed(Row, blank | known | values)


def _why(error: Exception) -> str:
    if isinstance(error, subprocess.CalledProcessError):
        said = (error.stderr or error.stdout or "").strip()
        return f"exit status {error.returncode}: {said[-2000:]}"
    return f"{type(error).__name__}: {error}"


def measure_unit(
    unit: list[Task],
    root: str,
    limit_s: float,
    slow: set[str],
    machine: Machine,
    keep: bool = False,
) -> Iterator[tuple[Task, Row]]:
    """Measure tasks in order. ``slow`` holds the names that took too long, and grows."""
    golden: dict[tuple, str] = {}
    crowded: set[str] = set()
    shared = tempfile.mkdtemp(dir=root)
    for task in unit:
        if slow & set(task.easier):
            slow.add(task.name)
            why = f"not run: an easier setting took over {limit_s:g} s"
            yield task, _row(task, error=why, slow=True)
            continue
        folder = tempfile.mkdtemp(dir=shared)
        try:
            assert task.codec.format
            encoding = task.codec.operation == Operation.ENCODE
            extension = EXTENSIONS[task.codec.format] if encoding else "ppm"
            output = os.path.join(folder, f"output.{extension}")
            seconds = _time_codec(task, output, limit_s, machine, crowded)
            with machine.shared():
                found = _judge(task, output, folder, golden, shared, seconds)
            yield task, _row(task, **found)
        except TooSlow as error:
            slow.add(task.name)
            yield task, _row(task, error=str(error), slow=True)
        except Exception as error:
            yield task, _row(task, error=_why(error))
        if not keep:
            shutil.rmtree(folder)
    if not keep:
        shutil.rmtree(shared)


def _status(task: Task, row: Row) -> str:
    if row["error"]:
        return f"{'–' if row['slow'] else '✗'} {task.name}: {row['error']}"
    parts = [f"{row['filesize']:,} bytes", f"SSIMULACRA2 {row['ssimulacra2']:.2f}"]
    parts.append(f"{row['time_s']:.2f} s")
    exact = row["bit_exact"] if row["planes_exact"] is None else row["planes_exact"]
    if exact is False:
        parts.append("pixels differ")
    return f"✓ {task.name}: {', '.join(parts)}"


def measure(
    tasks: list[Task],
    limit_s: float,
    jobs: int,
    save: Callable[[Task, Row], None],
    slow: set[str],
    cores: list[int] | None = None,
    keep: bool = False,
) -> None:
    """Measure every task, ``jobs`` units at a time, with one thread each.

    ``save`` sees each row at once, from one thread at a time. ``slow`` names tasks that
    are already known to take too long."""
    ordered = sorted(tasks, key=lambda task: task.unit)  # keeps the order within one
    units = [list(unit) for _, unit in groupby(ordered, key=lambda task: task.unit)]
    root = tempfile.mkdtemp(prefix="bench-")
    machine = Machine(jobs)
    if keep:
        print(f"Files are kept in {root}")
    lock, stop, done = threading.Lock(), threading.Event(), 0
    assign: queue.Queue[int] = queue.Queue()
    for i in range(jobs if cores else 0):
        assign.put(cores[i % len(cores)] if cores else 0)

    def work(unit: list[Task]) -> None:
        nonlocal done
        # Each unit only asks about its own names.
        for task, row in measure_unit(unit, root, limit_s, slow, machine, keep):
            with lock:
                done += 1
                save(task, row)
                print(f"[{done}/{len(tasks)}] {_status(task, row)}", flush=True)
            if stop.is_set():
                return

    pool = ThreadPoolExecutor(jobs, "", pin_worker, (assign,))
    try:
        for future in [pool.submit(work, unit) for unit in units]:
            future.result()
    finally:
        # Ctrl-C and errors: finish what is running, start nothing else.
        stop.set()
        pool.shutdown(cancel_futures=True)
        if not keep:
            shutil.rmtree(root, ignore_errors=True)
