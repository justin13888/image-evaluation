#!/usr/bin/env bash
# Prepare a fresh checkout. Safe to repeat: finished steps are skipped.
set -euo pipefail
cd "$(dirname "$0")/.."

declare -A packages=(
    [gcc]=gcc [g++]=g++ [cmake]=cmake [make]=make [ninja]=ninja-build
    [pkg-config]=pkg-config [cargo]=rust [taskset]=util-linux
)
missing=()
for tool in "${!packages[@]}"; do
    command -v "$tool" >/dev/null || missing+=("${packages[$tool]}")
done
if [ "${#missing[@]}" -gt 0 ]; then
    if command -v dnf >/dev/null; then
        # Fedora spells a few of them differently.
        names=$(printf '%s\n' "${missing[@]}" | sed 's/^g++$/gcc-c++/; s/^rust$/rustup/')
        install="sudo dnf install"
    else
        names=$(printf '%s\n' "${missing[@]}" | sed 's/^rust$/rustup/')
        install="sudo apt-get install"
    fi
    echo "Some programs are missing. Install them, then run this again:" >&2
    echo "  $install $(echo "$names" | sort -u | tr '\n' ' ')" >&2
    exit 1
fi

# Not in mise.toml: builds share one sccache server per user, and a second
# version could not talk to it.
if ! command -v sccache >/dev/null; then
    echo "sccache is missing. Install it with 'mise use -g sccache', then run this again." >&2
    exit 1
fi

git submodule update --init --recursive --depth 1 --jobs 4
uv sync --frozen
uv run python vendor/build_vendor.py
./bench compile
