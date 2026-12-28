#!/usr/bin/env bash
# Prepare a fresh checkout. Safe to repeat: finished steps are skipped.
set -euo pipefail
cd "$(dirname "$0")/.."

declare -A packages=(
    [gcc]=gcc [g++]=g++ [cmake]=cmake [make]=make [ninja]=ninja-build
    [ccache]=ccache [autoconf]=autoconf [automake]=automake [pkg-config]=pkg-config
    [convert]=imagemagick [cargo]=rust [taskset]=util-linux
    [/usr/bin/time]=time
)
missing=()
for tool in "${!packages[@]}"; do
    command -v "$tool" >/dev/null || missing+=("${packages[$tool]}")
done
if [ "${#missing[@]}" -gt 0 ]; then
    if command -v dnf >/dev/null; then
        # Fedora spells a few of them differently.
        names=$(printf '%s\n' "${missing[@]}" | sed 's/^g++$/gcc-c++/; s/^imagemagick$/ImageMagick/; s/^rust$/rustup/')
        install="sudo dnf install"
    else
        names=$(printf '%s\n' "${missing[@]}" | sed 's/^rust$/rustup/')
        install="sudo apt-get install"
    fi
    echo "Some programs are missing. Install them, then run this again:" >&2
    echo "  $install $(echo "$names" | sort -u | tr '\n' ' ')" >&2
    exit 1
fi

# From mise.toml, not the system: a distribution may ship 2.x, whose JSON
# bench_lib/runner.py cannot read.
hyperfine_version=$(hyperfine --version 2>/dev/null || true)
if [[ "$hyperfine_version" != "hyperfine 1."* ]]; then
    echo "hyperfine 1.x is needed, found: ${hyperfine_version:-none}." >&2
    echo "Run 'mise install', then run this again with 'mise run setup'." >&2
    exit 1
fi

git submodule update --init --recursive --depth 1 --jobs 4
uv sync --frozen
uv run python vendor/build_vendor.py
./bench compile
