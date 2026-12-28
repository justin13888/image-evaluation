"""Compiles codecs. Everything is built from source, on the machine that runs it."""

import hashlib
import os
import shutil
import subprocess
import sys
import tomllib
from collections.abc import Collection, Iterable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from bench_lib.catalog import review
from bench_lib.catalog.model import Codec
from bench_lib.catalog.registry import project_of
from bench_lib.execution.system_info import IQA_CLI_VERSION
from bench_lib.paths import PROJECT_ROOT
from bench_lib.toolchain import build_jobs, compiler_env, cpu_target

ROOT = Path(PROJECT_ROOT)
VENDOR = ROOT / "vendor"
INSTALLED = VENDOR / "install"
# Has nasm, which the SIMD code of most codecs needs.
VENDOR_BIN = INSTALLED / "common" / "bin"


def _run(command: list[str], what: str, folder: Path, env: dict[str, str]) -> None:
    done = subprocess.run(command, cwd=folder, env=env, capture_output=True, text=True)
    if done.returncode:
        said = (done.stdout + done.stderr).strip().splitlines()[-100:]
        raise RuntimeError(f"building {what} failed:\n" + "\n".join(said))


def _env(**more: str) -> dict[str, str]:
    path = f"{VENDOR_BIN}{os.pathsep}{os.environ.get('PATH', '')}"
    return os.environ | {"PATH": path} | more


def rust_env() -> dict[str, str]:
    """For every cargo build of a codec, so none lacks the instructions of this CPU.

    Some crates contain C or C++ (gamut-jxl compiles libjxl). It needs them as well, or
    the crate looks slower than it is."""
    native = {
        name: f"{os.environ.get(name, '')} -march={cpu_target()}".strip()
        for name in ("CFLAGS", "CXXFLAGS")
    }
    # The largest compiler process seen took 0.6 GB; this leaves some room.
    jobs = os.environ.get("CARGO_BUILD_JOBS") or str(build_jobs(1))
    target = f"-C target-cpu={cpu_target()}"
    return _env(**native, CARGO_BUILD_JOBS=jobs, RUSTFLAGS=target)


def build_rust(programs: Iterable[str]) -> None:
    """Only the named programs, but each exactly as in a build of all of them.

    ``--workspace`` does that: Cargo picks the features of shared dependencies from the
    selected packages, so with ``--package`` they would depend on what else is built."""
    names = [word for program in sorted(programs) for word in ("--bin", program)]
    if names:
        command = ["cargo", "build", "--release", "--workspace", *names]
        subprocess.run(command, check=True, cwd=ROOT, env=rust_env())


def _start_clean_if_stale(build: Path) -> None:
    """When a vendored library or the place of the repository changed. Make does not
    track every archive it links, so it could keep a program with the old codec."""
    state = hashlib.sha256(str(build).encode())
    for stamp in sorted((INSTALLED / "stamps").glob("*")):
        state.update(f"{stamp.name}={stamp.read_text()}".encode())
    marker = build / ".vendor-stamp"
    if marker.exists() and marker.read_text() == state.hexdigest():
        return
    shutil.rmtree(build, ignore_errors=True)
    build.mkdir()
    marker.write_text(state.hexdigest())


def build_cpp(folder: Path) -> None:
    build = folder / "build"
    _start_clean_if_stale(build)
    # libjpeg-turbo and mozjpeg install files of the same names, so they have their own.
    prefixes = [INSTALLED / "common", INSTALLED / folder.name]
    configs = [
        str(prefixes[0] / name / "pkgconfig") for name in ("lib", "lib64", "share")
    ]
    if own := os.environ.get("PKG_CONFIG_PATH"):
        configs.append(own)
    env = _env(**compiler_env(), PKG_CONFIG_PATH=os.pathsep.join(configs))
    configure = ["cmake", "..", "-DCMAKE_BUILD_TYPE=Release"]
    configure += [
        f"-DCMAKE_{language}_COMPILER_LAUNCHER=sccache" for language in ("C", "CXX")
    ]
    configure.append(
        f"-DCMAKE_PREFIX_PATH={';'.join(str(p) for p in prefixes if p.exists())}"
    )
    _run(configure, folder.name, build, env)
    _run(["make", f"-j{os.cpu_count() or 1}"], folder.name, build, env)
    print(f"  ✓ {folder.name}")


def _vendored(folders: Iterable[Path]) -> list[str]:
    """Names of what ``vendor/build_vendor.py`` must build for these codecs."""
    sys.path.insert(0, str(VENDOR))
    from build_vendor import SOURCES  # ty: ignore[import-not-found]

    used = set()
    for folder in folders:
        lock = tomllib.loads((folder / "upstream.lock").read_text())
        used |= lock["versions"].keys()
    # Every C++ program links the last two.
    return ["nasm", "zlib", "mimalloc"] + [
        step for step, source in SOURCES.items() if source in used
    ]


def install_iqa_cli() -> None:
    """Does nothing if this version is already there."""
    command = ["cargo", "install", "iqa-cli", "--version", f"={IQA_CLI_VERSION}"]
    command += ["--locked", "--root", str(ROOT / "target")]
    subprocess.run(command, check=True, env=rust_env())


def build_folders(folders: Iterable[Path], only: Collection[str] = ()) -> None:
    """Build the codecs in these folders of ``implementations/``, and nothing else.

    ``only`` names the Rust programs to build, if not all of them."""
    folders = list(folders)
    cpp = [folder for folder in folders if folder.parent.name == "cpp"]
    vendored = _vendored(cpp) if cpp else ["nasm"]
    print(f"Building libraries: {', '.join(vendored)}", flush=True)
    script = str(VENDOR / "build_vendor.py")
    subprocess.run([sys.executable, script, *vendored], check=True)
    print("Building codecs", flush=True)
    names = {
        path.name
        for folder in folders
        if folder not in cpp
        for path in review.programs(folder).values()
    }
    build_rust(names & set(only) if only else names)
    # Every C++ build runs the lock tool, which only one of them should compile.
    tool = ["cargo", "build", "--quiet", "--package", "upstream-lock"]
    subprocess.run(tool, check=True, cwd=ROOT)
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(build_cpp, cpp))


def build(codecs: Iterable[Codec]) -> None:
    codecs = list(codecs)
    folders = {project_of(codec.name).folder for codec in codecs}
    programs = {Path(codec.program).name for codec in codecs}
    build_folders([ROOT / folder for folder in sorted(folders)], programs)


def check_built(codecs: Iterable[Codec]) -> None:
    """Every program exists and has exactly the settings the catalog lists."""
    for codec in codecs:
        program = ROOT / codec.program
        if not program.exists():
            raise RuntimeError(f"{codec.name} is not built; leave out --skip-build")
        if not review.matches(codec, program):
            raise RuntimeError(
                f"{program} has other settings than settings.json says; "
                f"run `./bench review {codec.project}`"
            )
