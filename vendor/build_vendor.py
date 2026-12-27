#!/usr/bin/env python3
"""Build all vendored C/C++ libraries from source to local install prefixes."""

import glob
import hashlib
import inspect
import json
import os
import platform
import shlex
import shutil
import stat
import subprocess
import sys

# Project root is one level up from this script
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
VENDOR_DIR = SCRIPT_DIR

sys.path.insert(0, PROJECT_ROOT)
from bench_lib.toolchain import build_jobs, compiler_env  # noqa: E402

# Install prefixes
INSTALL_COMMON = os.path.join(VENDOR_DIR, "install", "common")
INSTALL_LIBJPEG_TURBO = os.path.join(VENDOR_DIR, "install", "libjpeg-turbo")
INSTALL_MOZJPEG = os.path.join(VENDOR_DIR, "install", "mozjpeg")
# jpegli bundles its own highway, which need not match libjxl's, so it gets a
# prefix of its own instead of overwriting libhwy.a in the common one.
INSTALL_JPEGLI = os.path.join(VENDOR_DIR, "install", "jpegli")

# Vendored build tools (currently just nasm) install here. The directory is
# prepended to PATH before any library is built so a fresh machine needs no
# system-wide nasm — see build_nasm() and _prepend_vendor_bin_to_path().
INSTALL_COMMON_BIN = os.path.join(INSTALL_COMMON, "bin")

# One fingerprint per built library (see fingerprint()).
STAMP_DIR = os.path.join(VENDOR_DIR, "install", "stamps")

# Build directories
# (VENDOR_BUILD_DIR overrides the location, e.g. to build from scratch without
# touching an existing tree.)
BUILD_DIR = os.environ.get("VENDOR_BUILD_DIR") or os.path.join(VENDOR_DIR, "build")

# Compiler flags
OPT_FLAGS = ["-O3", "-march=native", "-fPIC"]

# `cmake --build --parallel` without a number runs `make -j`, which has no job
# limit and can exhaust memory on the large C++ codecs. Always pass one. The
# largest C++ files need about 0.75 GB each to compile.
BUILD_JOBS = os.environ.get("CMAKE_BUILD_PARALLEL_LEVEL") or str(build_jobs(0.75))


def run(cmd, cwd=None, env=None, label=None):
    """Run a command, exit on failure."""
    label_str = f"[{label}] " if label else ""
    print(f"  {label_str}$ {' '.join(cmd)}")
    result = subprocess.run(cmd, cwd=cwd, env=env)
    if result.returncode != 0:
        print(f"\nERROR: Command failed (exit {result.returncode})")
        sys.exit(result.returncode)


def cmake_build(
    src_dir,
    build_subdir,
    install_prefix,
    cmake_args=None,
    label=None,
    extra_env=None,
):
    """Configure and build a CMake project."""
    build_dir = os.path.join(BUILD_DIR, build_subdir)
    os.makedirs(build_dir, exist_ok=True)
    os.makedirs(install_prefix, exist_ok=True)

    env = os.environ.copy()
    if extra_env:
        env.update(extra_env)
    cflags = " ".join(OPT_FLAGS)
    env["CFLAGS"] = cflags
    env["CXXFLAGS"] = cflags

    configure_cmd = [
        "cmake",
        src_dir,
        f"-DCMAKE_INSTALL_PREFIX={install_prefix}",
        "-DCMAKE_BUILD_TYPE=Release",
        "-DBUILD_SHARED_LIBS=OFF",
        "-DCMAKE_C_COMPILER_LAUNCHER=ccache",
        "-DCMAKE_CXX_COMPILER_LAUNCHER=ccache",
        "-DCMAKE_POSITION_INDEPENDENT_CODE=ON",
    ] + (cmake_args or [])

    run(configure_cmd, cwd=build_dir, env=env, label=label)
    run(
        ["cmake", "--build", ".", "--parallel", BUILD_JOBS],
        cwd=build_dir,
        env=env,
        label=label,
    )
    run(["cmake", "--install", "."], cwd=build_dir, env=env, label=label)


def build_zlib():
    label = "zlib"
    src = os.path.join(VENDOR_DIR, "zlib")
    cmake_build(
        src,
        "zlib",
        INSTALL_COMMON,
        cmake_args=["-DZLIB_BUILD_EXAMPLES=OFF"],
        label=label,
    )


def build_mimalloc():
    label = "mimalloc"
    src = os.path.join(VENDOR_DIR, "mimalloc")
    cmake_build(
        src,
        "mimalloc",
        INSTALL_COMMON,
        cmake_args=[
            "-DMI_BUILD_TESTS=OFF",
            "-DMI_BUILD_SHARED=OFF",
        ],
        label=label,
    )


def build_libjpeg_turbo():
    label = "libjpeg-turbo"
    src = os.path.join(VENDOR_DIR, "libjpeg-turbo")
    cmake_build(
        src,
        "libjpeg-turbo",
        INSTALL_LIBJPEG_TURBO,
        cmake_args=[
            "-DENABLE_SHARED=OFF",
            f"-DZLIB_ROOT={INSTALL_COMMON}",
        ],
        label=label,
    )


def build_mozjpeg():
    label = "mozjpeg"
    src = os.path.join(VENDOR_DIR, "mozjpeg")
    cmake_build(
        src,
        "mozjpeg",
        INSTALL_MOZJPEG,
        cmake_args=[
            "-DENABLE_SHARED=OFF",
            f"-DCMAKE_PREFIX_PATH={INSTALL_COMMON}",
            f"-DZLIB_ROOT={INSTALL_COMMON}",
            f"-DPNG_ROOT={INSTALL_COMMON}",
            # Enable CMP0074 so <Pkg>_ROOT variables are respected by find_package
            "-DCMAKE_POLICY_DEFAULT_CMP0074=NEW",
            # mozjpeg requires CMake 2.8.12; CMake ≥4.x dropped compat < 3.5
            "-DCMAKE_POLICY_VERSION_MINIMUM=3.5",
        ],
        label=label,
    )


def build_libpng():
    label = "libpng"
    src = os.path.join(VENDOR_DIR, "libpng")
    cmake_build(
        src,
        "libpng",
        INSTALL_COMMON,
        cmake_args=[
            "-DPNG_SHARED=OFF",
            "-DPNG_TESTS=OFF",
            f"-DZLIB_ROOT={INSTALL_COMMON}",
        ],
        label=label,
    )


def build_spng():
    label = "spng"
    src = os.path.join(VENDOR_DIR, "spng")
    cmake_build(
        src,
        "spng",
        INSTALL_COMMON,
        cmake_args=[
            f"-DCMAKE_PREFIX_PATH={INSTALL_COMMON}",
        ],
        label=label,
    )


def build_dav1d():
    label = "dav1d"
    src = os.path.join(VENDOR_DIR, "dav1d")
    build_dir = os.path.join(BUILD_DIR, "dav1d")
    os.makedirs(build_dir, exist_ok=True)
    os.makedirs(INSTALL_COMMON, exist_ok=True)

    env = os.environ.copy()
    cflags = " ".join(OPT_FLAGS)
    env["CFLAGS"] = cflags

    run(
        [
            "meson",
            "setup",
            build_dir,
            src,
            f"--prefix={INSTALL_COMMON}",
            "--default-library=static",
            "--buildtype=release",
            "-Denable_tools=false",
            "-Denable_tests=false",
        ],
        label=label,
        env=env,
    )
    run(["ninja", "-C", build_dir], label=label, env=env)
    run(["ninja", "-C", build_dir, "install"], label=label, env=env)


def _prepend_vendor_bin_to_path():
    """Put the vendored tools bin dir (nasm) at the front of PATH.

    Every build step copies os.environ, so mutating PATH here makes the vendored
    nasm visible to cmake (aom), meson (dav1d), cargo/nasm-rs (rav1d), and the
    libjpeg-turbo / mozjpeg / SVT-AV1 / libwebp SIMD assembler invocations —
    without requiring a system-wide nasm install.
    """
    os.makedirs(INSTALL_COMMON_BIN, exist_ok=True)
    path = os.environ.get("PATH", "")
    if INSTALL_COMMON_BIN not in path.split(os.pathsep):
        os.environ["PATH"] = INSTALL_COMMON_BIN + os.pathsep + path


def build_nasm():
    """Build the NASM assembler from the vendored submodule.

    NASM assembles the x86-64 SIMD kernels in aom, dav1d, rav1d, libjpeg-turbo,
    mozjpeg, SVT-AV1 and libwebp. It is the one build tool not provided by the
    C/C++/Rust language toolchains, so vendoring it lets a fresh machine run the
    benchmark without `apt install nasm` / `brew install nasm`. Must run before
    every other step so they pick up the installed binary via PATH.
    """
    label = "nasm"
    sentinel = os.path.join(INSTALL_COMMON_BIN, "nasm")
    src = os.path.join(VENDOR_DIR, "nasm")
    if not os.path.exists(os.path.join(src, "autogen.sh")):
        raise RuntimeError(
            "vendor/nasm submodule is empty — run "
            "`git submodule update --init --depth 1 vendor/nasm`"
        )
    # NASM is built in-tree (cwd = the submodule). Its autotools build does not
    # support a VPATH/out-of-tree build of the perl-generated x86 instruction
    # tables (the recipes redirect into x86/ without creating it first). The
    # nasm submodule is marked `ignore = dirty` in .gitmodules so these build
    # artifacts never surface as repo changes.
    # A git checkout ships no ./configure; autogen.sh generates it (autoconf).
    if not os.path.exists(os.path.join(src, "configure")):
        run(["sh", "autogen.sh"], cwd=src, label=label)
    run(["./configure"], cwd=src, label=label)
    # The default target builds only the nasm/ndisasm binaries — no man pages,
    # so asciidoc/xmlto are not required.
    run(["make", f"-j{os.cpu_count() or 1}"], cwd=src, label=label)

    os.makedirs(INSTALL_COMMON_BIN, exist_ok=True)
    shutil.copy2(os.path.join(src, "nasm"), sentinel)
    print(f"  [{label}] Installed nasm to {sentinel}")


def _make_nasm_shim() -> str:
    """
    Return path to a nasm shim script, creating it if needed.

    Root cause: aom cmake's test_nasm() runs
        nasm -hf
    and checks whether the output contains the literal string "-Ox" to confirm
    multipass optimization support.  In nasm 2.x, `nasm -hf` printed a full
    help page that included "-Ox".  In nasm 3.x, `-hf` only lists output
    formats; "-Ox" moved to a separate help section (`nasm -h`), so the grep
    never matches and cmake rejects nasm 3.x as "unsupported".

    The shim intercepts the `-hf` invocation and appends the "-Ox" line that
    cmake expects, while forwarding every other invocation to real nasm. The
    vendored nasm (built by build_nasm()) is preferred; a system nasm on PATH is
    used as a fallback.
    """
    nasm_real = os.path.join(INSTALL_COMMON_BIN, "nasm")
    if not os.path.exists(nasm_real):
        nasm_real = shutil.which("nasm")
    if not nasm_real:
        raise RuntimeError("nasm not found (vendored build missing and none on PATH)")

    shim_path = os.path.join(BUILD_DIR, "nasm_shim.sh")
    os.makedirs(BUILD_DIR, exist_ok=True)
    with open(shim_path, "w") as f:
        f.write(f"""\
#!/bin/bash
# nasm shim: aom cmake test_nasm() greps for "-Ox" in `nasm -hf` output.
# nasm 3.x moved -Ox out of the -hf help text, breaking that check.
# Intercept -hf and append the expected line; pass everything else through.
if [[ "$*" == "-hf" ]]; then
    {nasm_real} -hf 2>&1
    echo "    -Ox                     enable multipass optimization"
    exit 0
fi
exec {nasm_real} "$@"
""")
    os.chmod(
        shim_path,
        os.stat(shim_path).st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH,
    )
    return shim_path


def build_aom():
    label = "aom"
    src = os.path.join(VENDOR_DIR, "aom")
    nasm_shim = _make_nasm_shim()
    cmake_build(
        src,
        "aom",
        INSTALL_COMMON,
        cmake_args=[
            "-DENABLE_EXAMPLES=OFF",
            "-DENABLE_TESTS=OFF",
            "-DENABLE_TOOLS=OFF",
            # Do NOT set CONFIG_AV1_DECODER=0: libavif's codec_aom.c includes
            # aom/aom_decoder.h unconditionally, so the decoder headers must
            # be installed even though dav1d handles all actual decoding.
            # Point cmake at the shim so test_nasm() passes on nasm 3.x.
            # Real nasm compilations are forwarded unchanged by the shim.
            f"-DCMAKE_ASM_NASM_COMPILER={nasm_shim}",
        ],
        label=label,
    )


def build_svt_av1():
    label = "svt-av1"
    src = os.path.join(VENDOR_DIR, "SVT-AV1")
    cmake_build(
        src,
        "svt-av1",
        INSTALL_COMMON,
        cmake_args=[
            "-DBUILD_APPS=OFF",
            "-DBUILD_TESTING=OFF",
            "-DBUILD_DEC=OFF",
            "-DCMAKE_POLICY_VERSION_MINIMUM=3.5",
        ],
        label=label,
    )


def build_libgav1():
    label = "libgav1"
    src = os.path.join(VENDOR_DIR, "libgav1")
    cmake_build(
        src,
        "libgav1",
        INSTALL_COMMON,
        cmake_args=[
            "-DLIBGAV1_ENABLE_TESTS=OFF",
            "-DLIBGAV1_ENABLE_EXAMPLES=OFF",
            # libgav1 validates this option must be exactly 0 or 1 (not ON/OFF);
            # newer CMake's EQUAL no longer coerces ON->1, so pass 1 explicitly.
            "-DLIBGAV1_THREADPOOL_USE_STD_MUTEX=1",
            "-DCMAKE_POLICY_VERSION_MINIMUM=3.5",
        ],
        label=label,
    )


def build_rav1d():
    label = "rav1d"
    target_dir = os.path.join(BUILD_DIR, "rav1d")
    binary = os.path.join(target_dir, "release", "librav1d.a")
    installed = os.path.join(INSTALL_COMMON, "lib", "librav1d.a")
    manifest = os.path.join(VENDOR_DIR, "rav1d", "Cargo.toml")
    os.makedirs(target_dir, exist_ok=True)
    os.makedirs(os.path.join(INSTALL_COMMON, "lib"), exist_ok=True)

    env = os.environ.copy()
    env["RUSTFLAGS"] = "-C target-cpu=native"

    print(f"  [{label}] Building librav1d.a...")
    run(
        [
            "cargo",
            "build",
            "--lib",
            "--release",
            "--manifest-path",
            manifest,
            "--target-dir",
            target_dir,
        ],
        env=env,
        label=label,
    )

    # Copy to install prefix
    shutil.copy2(binary, installed)
    print(f"  [{label}] Installed librav1d.a to {installed}")


def build_libavif():
    label = "libavif"
    src = os.path.join(VENDOR_DIR, "libavif")

    # Build pkg-config paths to find vendored dav1d and aom
    pkg_lib_dirs = [
        os.path.join(INSTALL_COMMON, "lib", "pkgconfig"),
        os.path.join(INSTALL_COMMON, "lib64", "pkgconfig"),
        os.path.join(INSTALL_COMMON, "share", "pkgconfig"),
    ]
    # Also search subdirs (e.g. x86_64-linux-gnu)
    import glob as _glob

    for extra in _glob.glob(os.path.join(INSTALL_COMMON, "lib", "*", "pkgconfig")):
        pkg_lib_dirs.append(extra)

    existing_pkg = os.environ.get("PKG_CONFIG_PATH", "")
    pkg_config_path = os.pathsep.join(
        pkg_lib_dirs + ([existing_pkg] if existing_pkg else [])
    )

    cmake_build(
        src,
        "libavif",
        INSTALL_COMMON,
        cmake_args=[
            "-DAVIF_CODEC_DAV1D=SYSTEM",
            "-DAVIF_CODEC_AOM=SYSTEM",
            "-DAVIF_CODEC_SVT=SYSTEM",
            "-DAVIF_CODEC_LIBGAV1=SYSTEM",
            "-DAVIF_BUILD_APPS=OFF",
            "-DAVIF_BUILD_TESTS=OFF",
            "-DAVIF_LIBYUV=OFF",
            "-DAVIF_LIBSHARPYUV=OFF",
            f"-DCMAKE_PREFIX_PATH={INSTALL_COMMON}",
        ],
        label=label,
        extra_env={"PKG_CONFIG_PATH": pkg_config_path},
    )


def build_libjxl():
    label = "libjxl"
    src = os.path.join(VENDOR_DIR, "libjxl")
    cmake_build(
        src,
        "libjxl",
        INSTALL_COMMON,
        cmake_args=[
            "-DBUILD_TESTING=OFF",
            "-DJPEGXL_ENABLE_TOOLS=OFF",
            "-DJPEGXL_ENABLE_MANPAGES=OFF",
            "-DJPEGXL_ENABLE_BENCHMARK=OFF",
            "-DJPEGXL_ENABLE_EXAMPLES=OFF",
            # libjxl's third_party/sjpeg requires CMake 2.8.7; CMake ≥4.x dropped compat < 3.5
            "-DCMAKE_POLICY_VERSION_MINIMUM=3.5",
        ],
        label=label,
    )


# The jpegli archives the benchmark links, by CMake target.
JPEGLI_ARCHIVES = {
    "jpegli-static": "libjpegli-static.a",
    "jpegli_extras-internal": "libjpegli_extras-internal.a",
    "jpegli_cms": "libjpegli_cms.a",
    "jpegli_threads": "libjpegli_threads.a",
    "hwy": "libhwy.a",
}


def build_jpegli():
    """Build jpegli and stage it into INSTALL_JPEGLI.

    jpegli (Google's perceptually-tuned JPEG codec) lived in libjxl up to v0.11
    and is now a separate repository. The targets the benchmark needs have no
    install rule: jpegli-static is the codec, and jpegli_extras-internal carries
    the sRGB<->XYB transform and XYB ICC handling (jpegli::extras::EncodeJpeg /
    DecodeJpeg) that a raw jpegli or plain libjpeg call cannot do. So only those
    targets are built, never the tools, and copied into the prefix by hand with
    the generated headers.
    """
    label = "jpegli"
    lib_dst_dir = os.path.join(INSTALL_JPEGLI, "lib")
    build_dir = os.path.join(BUILD_DIR, "jpegli")
    os.makedirs(build_dir, exist_ok=True)
    env = os.environ.copy()
    env["CFLAGS"] = env["CXXFLAGS"] = " ".join(OPT_FLAGS)
    run(
        [
            "cmake",
            os.path.join(VENDOR_DIR, "jpegli"),
            "-DCMAKE_BUILD_TYPE=Release",
            "-DBUILD_SHARED_LIBS=OFF",
            "-DCMAKE_C_COMPILER_LAUNCHER=ccache",
            "-DCMAKE_CXX_COMPILER_LAUNCHER=ccache",
            "-DCMAKE_POSITION_INDEPENDENT_CODE=ON",
            "-DCMAKE_POLICY_VERSION_MINIMUM=3.5",
            "-DBUILD_TESTING=OFF",
            # Defines the jpegli_extras targets; the tools themselves stay unbuilt.
            "-DJPEGLI_ENABLE_TOOLS=ON",
            "-DJPEGLI_ENABLE_JPEGLI_LIBJPEG=OFF",
            "-DJPEGLI_ENABLE_DOXYGEN=OFF",
            "-DJPEGLI_ENABLE_MANPAGES=OFF",
            "-DJPEGLI_ENABLE_BENCHMARK=OFF",
            "-DJPEGLI_ENABLE_JNI=OFF",
            # Compiled into jpegli_cms, so no separate lcms2 archive to link.
            "-DJPEGLI_ENABLE_SKCMS=ON",
            # The other image codecs in extras are unused here and would add
            # libpng/giflib/libjpeg/OpenEXR to the link; without them they
            # compile to stubs.
            "-DJPEGLI_ENABLE_SJPEG=OFF",
            "-DJPEGLI_ENABLE_OPENEXR=OFF",
            "-DJPEGLI_BUNDLE_LIBPNG=OFF",
            "-DCMAKE_DISABLE_FIND_PACKAGE_PNG=ON",
            "-DCMAKE_DISABLE_FIND_PACKAGE_GIF=ON",
            "-DCMAKE_DISABLE_FIND_PACKAGE_JPEG=ON",
        ],
        cwd=build_dir,
        env=env,
        label=label,
    )
    run(
        ["cmake", "--build", ".", "--parallel", BUILD_JOBS, "--target"]
        + list(JPEGLI_ARCHIVES),
        cwd=build_dir,
        env=env,
        label=label,
    )

    os.makedirs(lib_dst_dir, exist_ok=True)
    for name in JPEGLI_ARCHIVES.values():
        matches = glob.glob(os.path.join(build_dir, "**", name), recursive=True)
        if not matches:
            print(f"ERROR: jpegli built but {name} not found")
            sys.exit(1)
        shutil.copy2(matches[0], os.path.join(lib_dst_dir, name))
    # jpegli/{jconfig,jpeglib,jmorecfg}.h and the generated export headers.
    shutil.copytree(
        os.path.join(build_dir, "lib", "include", "jpegli"),
        os.path.join(INSTALL_JPEGLI, "include", "jpegli"),
        dirs_exist_ok=True,
    )
    print(f"  [{label}] Staged jpegli into {INSTALL_JPEGLI}")


def build_libwebp():
    label = "libwebp"
    src = os.path.join(VENDOR_DIR, "libwebp")
    cmake_build(
        src,
        "libwebp",
        INSTALL_COMMON,
        cmake_args=[
            "-DWEBP_BUILD_CWEBP=OFF",
            "-DWEBP_BUILD_DWEBP=OFF",
            "-DWEBP_BUILD_GIF2WEBP=OFF",
            "-DWEBP_BUILD_IMG2WEBP=OFF",
            "-DWEBP_BUILD_EXTRAS=OFF",
        ],
        label=label,
    )


# What each library is built from and which other steps it links or is assembled
# by. A change to any of them rebuilds it.
SOURCES = {
    "nasm": "nasm",
    "zlib": "zlib",
    "mimalloc": "mimalloc",
    "libpng": "libpng",
    "libjpeg-turbo": "libjpeg-turbo",
    "mozjpeg": "mozjpeg",
    "spng": "spng",
    "dav1d": "dav1d",
    "aom": "aom",
    "svt-av1": "SVT-AV1",
    "libgav1": "libgav1",
    "rav1d": "rav1d",
    "libavif": "libavif",
    "libjxl": "libjxl",
    "jpegli": "jpegli",
    "libwebp": "libwebp",
}
DEPENDS = {
    "libpng": ["zlib"],
    "libjpeg-turbo": ["nasm", "zlib"],
    "mozjpeg": ["nasm", "zlib", "libpng"],
    "spng": ["zlib"],
    "dav1d": ["nasm"],
    "aom": ["nasm"],
    "svt-av1": ["nasm"],
    "rav1d": ["nasm"],
    "libavif": ["dav1d", "aom", "svt-av1", "libgav1"],
    "libjxl": ["zlib", "libpng"],
    "libwebp": ["zlib", "libpng"],
}


def _output(cmd):
    # Inside a git hook these variables point every git command at the outer
    # repository, whatever -C says.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    result = subprocess.run(cmd, capture_output=True, text=True, env=env)
    if result.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd)} failed: {result.stderr.strip()}")
    return result.stdout


def source_state(src_dir):
    """Identify a submodule's sources: commit, nested commits and local edits.

    Refuses a nested submodule that is not on its recorded commit. A plain
    `git pull` or checkout leaves nested submodules behind, and building that
    mix would benchmark a codec nobody released."""
    git = ["git", "-C", src_dir]
    if os.path.realpath(_output([*git, "rev-parse", "--show-toplevel"]).strip()) != (
        os.path.realpath(src_dir)
    ):
        raise RuntimeError(
            f"{src_dir} is not checked out; run "
            "`git submodule update --init --recursive`"
        )
    nested = _output([*git, "submodule", "status", "--recursive"])
    missing = [line.split()[1] for line in nested.splitlines() if line[0] == "-"]
    # A few unused ones (googletest, test data) may be left out on purpose.
    if missing and len(missing) == len(nested.splitlines()):
        raise RuntimeError(
            f"{src_dir}: its nested submodules are not checked out. Run "
            "`git submodule update --init --recursive`"
        )
    drifted = [line.split()[1] for line in nested.splitlines() if line[0] in "+U"]
    if drifted:
        raise RuntimeError(
            f"{src_dir}: nested submodules are not on their recorded commits: "
            f"{', '.join(drifted)}. Run `git submodule update --init --recursive`"
        )
    return [
        _output([*git, "rev-parse", "HEAD"]),
        nested,
        _output([*git, "diff", "HEAD"]),
    ]


def machine_state():
    """Compilers and CPU: every library is built with -march=native."""
    state = [platform.machine()]
    for tool in (*compiler_env().values(), "rustc"):
        state.append(_output([*shlex.split(tool), "--version"]))
    try:
        with open("/proc/cpuinfo") as f:
            lines = f.read().splitlines()
        for field in ("model name", "flags", "Features"):
            state += [line for line in lines if line.startswith(field)][:1]
    except OSError:
        state.append(platform.processor())
    return state


def fingerprint(name, build_fn, machine, fingerprints):
    """Hash of everything that decides what a library's build produces."""
    parts = {
        "source": source_state(os.path.join(VENDOR_DIR, SOURCES[name])),
        "recipe": inspect.getsource(build_fn) + inspect.getsource(cmake_build),
        "flags": OPT_FLAGS,
        "machine": machine,
        "depends": {dep: fingerprints[dep] for dep in DEPENDS.get(name, [])},
    }
    return hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()


def _stamp_path(name):
    return os.path.join(STAMP_DIR, name)


def is_current(name, wanted):
    try:
        with open(_stamp_path(name)) as f:
            return f.read().strip() == wanted
    except FileNotFoundError:
        return False


def remove_previous(name):
    """Remove a library's old build tree and the files it installed, so a rebuild
    can neither reuse stale objects nor leave a versioned old copy to be found."""
    if os.path.exists(_stamp_path(name)):
        os.remove(_stamp_path(name))
    build_dir = os.path.join(BUILD_DIR, name)
    install_root = os.path.join(VENDOR_DIR, "install") + os.sep
    for log in ("install_manifest.txt", "meson-logs/install-log.txt"):
        path = os.path.join(build_dir, log)
        if not os.path.exists(path):
            continue
        with open(path) as f:
            installed = [line.strip() for line in f if not line.startswith("#")]
        for file in installed:
            if file.startswith(install_root) and os.path.isfile(file):
                os.remove(file)
    shutil.rmtree(build_dir, ignore_errors=True)


def main(targets=None):
    print("=" * 70)
    print("BUILDING VENDORED DEPENDENCIES")
    print("=" * 70)

    # nasm is built first; prepend its install dir to PATH so every later step
    # (and any tool they spawn) resolves the vendored assembler.
    _prepend_vendor_bin_to_path()
    os.environ.update(compiler_env())

    all_steps = [
        # nasm must precede every library that assembles x86-64 SIMD kernels.
        ("nasm", build_nasm),
        ("zlib", build_zlib),
        ("mimalloc", build_mimalloc),
        ("libpng", build_libpng),  # must precede mozjpeg (mozjpeg find_package(PNG))
        ("libjpeg-turbo", build_libjpeg_turbo),
        ("mozjpeg", build_mozjpeg),
        ("spng", build_spng),
        ("dav1d", build_dav1d),
        ("aom", build_aom),
        ("svt-av1", build_svt_av1),
        ("libgav1", build_libgav1),
        ("rav1d", build_rav1d),
        ("libavif", build_libavif),
        ("libjxl", build_libjxl),
        ("jpegli", build_jpegli),
        ("libwebp", build_libwebp),
        # Image-quality metrics come from the published iqa-cli binary, installed
        # from crates.io via `cargo install` (see bench_lib/build.install_iqa_cli);
        # no in-repo source and no vendored metric binary.
    ]

    # Optional positional args select a subset of steps to build (order
    # preserved). The Rust lint/test tasks only need `nasm` to compile rav1e's
    # SIMD; building the full C/C++ stack for them would be wasteful.
    if targets:
        known = {name for name, _ in all_steps}
        unknown = [t for t in targets if t not in known]
        if unknown:
            print(
                f"\nERROR: unknown build target(s): {', '.join(unknown)}\n"
                f"Available: {', '.join(name for name, _ in all_steps)}"
            )
            sys.exit(2)
    # A target also needs whatever it depends on.
    needed = set()
    pending = list(targets or [name for name, _ in all_steps])
    while pending:
        name = pending.pop()
        if name not in needed:
            needed.add(name)
            pending += DEPENDS.get(name, [])

    machine = machine_state()
    fingerprints = {}
    for name, fn in all_steps:
        if name not in needed:
            continue
        print(f"\n[{name}]")
        fingerprints[name] = fingerprint(name, fn, machine, fingerprints)
        if is_current(name, fingerprints[name]):
            print("  Up to date.")
            continue
        remove_previous(name)
        fn()
        os.makedirs(STAMP_DIR, exist_ok=True)
        with open(_stamp_path(name), "w") as f:
            f.write(fingerprints[name] + "\n")

    print("\n" + "=" * 70)
    if targets:
        print(f"Vendored target(s) built successfully: {', '.join(targets)}.")
    else:
        print("All vendored dependencies built successfully.")
    print("=" * 70)


if __name__ == "__main__":
    main(sys.argv[1:])
