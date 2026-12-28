#!/usr/bin/env python3
"""
Report benchmarked implementations that have a newer upstream release.

Each dependency source needs its own method:
  - Vendored git submodules are pinned to release tags, so the pinned commit is
    matched to its tag via `git ls-remote --tags` and compared against the newest
    stable tag sharing that tag's prefix (`v`, `nasm-`, or none).
  - The crates that `codec.toml` in implementations/rust/* names are resolved
    through Cargo.lock and compared against the newest release in the crates.io
    sparse index (the newest stable one, unless the locked version is itself a
    pre-release), or, if pinned to a commit, against the default branch.
  - nasm is built from a release archive whose version vendor/build_vendor.py names.

With --affects, the newer source is downloaded and compared with `upstream.lock`,
which lists what a person will have to look at when moving to it. That needs Rust
and the submodules; the rest needs only Python.

Exit status: 0 = everything current, 1 = something is outdated,
2 = a lookup failed (the report is incomplete).
"""

import argparse
import configparser
import glob
import io
import json
import os
import re
import subprocess
import sys
import tarfile
import tempfile
import tomllib
import traceback
import urllib.request
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from functools import partial

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

# Datasets, not implementations: no release cadence to track.
SKIPPED_SUBMODULES = {"vendor/codec-corpus"}

# libjpeg-turbo tags its betas x.y.90 / x.y.91 rather than with a suffix.
BETA_TAG_RULES: dict[str, Callable[[tuple[int, ...]], bool]] = {
    "vendor/libjpeg-turbo": lambda v: len(v) >= 3 and v[2] >= 90,
}

# Submodules whose upstream publishes no release tags. They are pinned to a commit
# and compared with the tip of the upstream default branch instead.
UNTAGGED_SUBMODULES = {"vendor/jpegli"}

NASM_REPOSITORY = "https://github.com/netwide-assembler/nasm.git"
SPARSE_INDEX = "https://index.crates.io/{}"
CRATE_FILE = "https://static.crates.io/crates/{0}/{0}-{1}.crate"
USER_AGENT = (
    "image-evaluation dependency freshness check "
    "(https://github.com/justin13888/image-evaluation)"
)
NETWORK_TIMEOUT_S = 60

# A release tag is an optional non-numeric prefix followed by a dotted version
# and nothing else, so `v1.6.0-rc1` / `1.5.0beta` are excluded as pre-releases.
RELEASE_TAG = re.compile(r"^(?P<prefix>[^0-9]*)(?P<version>\d+(?:\.\d+)*)$")


@dataclass
class Row:
    source: str
    name: str
    pinned: str
    latest: str
    used_by: list[str] = field(default_factory=list)
    # Codec folder to what its hand-written files have to deal with.
    affects: dict[str, str] = field(default_factory=dict)

    @property
    def outdated(self) -> bool:
        return self.pinned != self.latest


# --- Submodules ---


def parse_release_tag(tag: str) -> tuple[str, tuple[int, ...]] | None:
    """Split a release tag into (prefix, numeric version), or None if it is not one."""
    m = RELEASE_TAG.match(tag)
    if not m:
        return None
    return m["prefix"], tuple(int(p) for p in m["version"].split("."))


def parse_ls_remote(output: str) -> dict[str, str]:
    """Map tag name -> commit SHA from `git ls-remote --tags` output.

    Annotated tags list both the tag object and the peeled commit (`^{}`); the
    peeled commit wins, since that is what a submodule gitlink records.
    """
    tags: dict[str, str] = {}
    peeled: dict[str, str] = {}
    for line in output.splitlines():
        sha, _, ref = line.partition("\t")
        if not ref.startswith("refs/tags/"):
            continue
        name = ref.removeprefix("refs/tags/")
        if name.endswith("^{}"):
            peeled[name.removesuffix("^{}")] = sha
        else:
            tags[name] = sha
    tags.update(peeled)
    return tags


def pinned_release_tag(sha: str, tags: dict[str, str]) -> str | None:
    """The release tag pointing at `sha`, preferring the highest if several do."""
    candidates = [
        (parsed[1], tag)
        for tag, tag_sha in tags.items()
        if tag_sha == sha and (parsed := parse_release_tag(tag))
    ]
    return max(candidates)[1] if candidates else None


def latest_release_tag(
    prefix: str,
    tags: dict[str, str],
    is_beta: Callable[[tuple[int, ...]], bool] = lambda _: False,
) -> str:
    """The newest non-beta release tag sharing `prefix`."""
    family = [
        (parsed[1], tag)
        for tag in tags
        if (parsed := parse_release_tag(tag))
        and parsed[0] == prefix
        and not is_beta(parsed[1])
    ]
    return max(family)[1]


def git(*args: str) -> str:
    return subprocess.run(
        ["git", *args],
        cwd=REPO_ROOT,
        # Fail instead of hanging on a credential prompt for an unreachable remote.
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
        check=True,
        capture_output=True,
        text=True,
        timeout=NETWORK_TIMEOUT_S,
    ).stdout


def list_submodules() -> list[tuple[str, str]]:
    """(path, url) for every submodule in .gitmodules, in file order."""
    parser = configparser.ConfigParser()
    parser.read(os.path.join(REPO_ROOT, ".gitmodules"))
    submodules = [
        (parser[section]["path"], parser[section]["url"])
        for section in parser.sections()
        if section.startswith("submodule ")
    ]
    # ConfigParser ignores a missing file; finding nothing must not read as current.
    if not submodules:
        raise LookupError("no submodules found in .gitmodules")
    return submodules


def check_submodule(path: str, url: str) -> Row:
    # The gitlink in HEAD's tree, so no submodule checkout is needed.
    sha = git("ls-tree", "HEAD", path).split()[2]
    if path in UNTAGGED_SUBMODULES:
        head = git("ls-remote", url, "HEAD").split()[0]
        return Row("submodule", path, sha[:12], head[:12])
    tags = parse_ls_remote(git("ls-remote", "--tags", url))
    pinned = pinned_release_tag(sha, tags)
    if pinned is None:
        raise LookupError(f"pinned commit {sha[:12]} is not a release tag")
    parsed = parse_release_tag(pinned)
    if parsed is None:
        raise LookupError(f"{pinned} is not a release tag")
    prefix, _ = parsed
    is_beta = BETA_TAG_RULES.get(path, lambda _: False)
    return Row("submodule", path, pinned, latest_release_tag(prefix, tags, is_beta))


def nasm_version() -> str:
    with open(os.path.join(REPO_ROOT, "vendor", "build_vendor.py")) as f:
        match = re.search(r'^NASM_VERSION = "(.+)"$', f.read(), re.MULTILINE)
    if match is None:
        raise LookupError("no NASM_VERSION in vendor/build_vendor.py")
    return match[1]


def check_nasm(url: str) -> Row:
    tags = parse_ls_remote(git("ls-remote", "--tags", url))
    latest = latest_release_tag("nasm-", tags).removeprefix("nasm-")
    return Row("archive", "nasm", nasm_version(), latest)


# --- crates.io codecs ---


def semver_key(version: str) -> tuple:
    """Semver precedence key: a pre-release sorts below its release, and dotted
    pre-release identifiers compare numerically when numeric (rc.9 < rc.10)."""
    core, _, pre = version.partition("+")[0].partition("-")
    nums = tuple(int(p) for p in core.split("."))
    if not pre:
        return nums, 1, ()
    idents = tuple(
        (0, int(p), "") if p.isdigit() else (1, 0, p) for p in pre.split(".")
    )
    return nums, 0, idents


def is_prerelease(version: str) -> bool:
    return "-" in version.partition("+")[0]


def locked_version(lock: dict, parent: str, dep: str) -> str:
    """The version of `dep` that Cargo.lock resolved for package `parent`.

    A lock dependency entry is `name` when only one version of the crate is in the
    lock, and `name version` when several are.
    """
    (pkg,) = [p for p in lock["package"] if p["name"] == parent]
    for entry in pkg.get("dependencies", []):
        name, _, version = entry.partition(" ")
        if name != dep:
            continue
        if version:
            return version.split(" ")[0]
        (only,) = [p["version"] for p in lock["package"] if p["name"] == dep]
        return only
    raise LookupError(f"{parent}: {dep} is not in Cargo.lock")


def resolve_crate(lock: dict, package: str, spec: str) -> tuple[str, str]:
    """(crate, locked version) of a crate as codec.toml names it: `image/png` is the
    `png` that `image` resolves to."""
    parent, _, crate = spec.rpartition("/")
    return crate, locked_version(lock, parent or package, crate)


def watched(kind: str) -> list[tuple[str, str]]:
    """(codec folder, library) for every `crate` or `vendor` in a codec.toml."""
    folders = sorted(
        glob.glob(os.path.join(REPO_ROOT, "implementations", "*", "*", ""))
    )
    found = []
    for folder in folders:
        with open(os.path.join(folder, "codec.toml"), "rb") as f:
            upstream = tomllib.load(f).get("upstream", [])
        name = os.path.relpath(folder, REPO_ROOT)
        found += [(name, entry[kind]) for entry in upstream if kind in entry]
    if not found:
        raise LookupError("no codec names a library in its codec.toml")
    return found


def collect_crate_pins() -> dict[tuple[str, str], list[str]]:
    """(crate, locked version) -> codec folders, for crates from crates.io."""
    with open(os.path.join(REPO_ROOT, "Cargo.lock"), "rb") as f:
        lock = tomllib.load(f)
    released = {
        (p["name"], p["version"])
        for p in lock["package"]
        if p.get("source", "").startswith("registry+")
    }
    pins: dict[tuple[str, str], list[str]] = {}
    for folder, spec in watched("crate"):
        with open(os.path.join(REPO_ROOT, folder, "Cargo.toml"), "rb") as f:
            package = tomllib.load(f)["package"]["name"]
        pin = resolve_crate(lock, package, spec)
        if pin in released:
            pins.setdefault(pin, []).append(folder)
    return pins


def git_dependencies(manifest: dict) -> dict[str, tuple[str, list[str]]]:
    """Repository URL -> (pinned commit, crates) from [workspace.dependencies].

    One repository's crates are developed together, so two commits of it is a
    mistake rather than a choice."""
    pins: dict[str, tuple[str, list[str]]] = {}
    for name, spec in manifest["workspace"].get("dependencies", {}).items():
        if not isinstance(spec, dict) or "git" not in spec:
            continue
        url, rev = spec["git"], spec["rev"]
        known, crates = pins.setdefault(url, (rev, []))
        if known != rev:
            raise LookupError(f"{url} is pinned to both {known} and {rev}")
        crates.append(name)
    return pins


def check_git_dependency(url: str, rev: str, crates: list[str]) -> Row:
    out = git("ls-remote", url, "HEAD")
    return Row("git", url.rsplit("/", 1)[-1], rev[:12], out.split()[0][:12], crates)


def sparse_index_path(name: str) -> str:
    """The crate's file path in the crates.io sparse index."""
    name = name.lower()
    if len(name) <= 2:
        return f"{len(name)}/{name}"
    if len(name) == 3:
        return f"3/{name[0]}/{name}"
    return f"{name[:2]}/{name[2:4]}/{name}"


def latest_crate_version(index_lines: list[str], locked: str) -> str:
    """Newest non-yanked release to compare `locked` against: the newest stable
    one, or the newest of any kind when `locked` is itself a pre-release."""
    versions = [
        entry["vers"]
        for line in index_lines
        if line.strip() and not (entry := json.loads(line))["yanked"]
    ]
    if not is_prerelease(locked):
        versions = [v for v in versions if not is_prerelease(v)]
    return max([*versions, locked], key=semver_key)


def download(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=NETWORK_TIMEOUT_S) as response:
        return response.read()


def check_crate(name: str, locked: str, used_by: list[str]) -> Row:
    # The sparse index is a static CDN, unlike the rate-limited crates.io API.
    lines = download(SPARSE_INDEX.format(sparse_index_path(name))).decode().splitlines()
    return Row("crate", name, locked, latest_crate_version(lines, locked), used_by)


# --- What a newer version would change ---


def clone(url: str, ref: str, folder: str) -> None:
    where = ["--branch", ref] if ref else []
    git("clone", "--quiet", "--depth=1", *where, url, folder)


def crate_folder(root: str, crate: str) -> str:
    """Where a repository keeps a crate."""
    for path in glob.glob(os.path.join(root, "**", "Cargo.toml"), recursive=True):
        with open(path, "rb") as f:
            if tomllib.load(f).get("package", {}).get("name") == crate:
                return os.path.dirname(path)
    raise LookupError(f"no crate {crate} in the newest version")


def compare(folder: str, library: str, root: str) -> str:
    tool = ["cargo", "run", "--quiet", "--package", "upstream-lock", "--", "newer"]
    done = subprocess.run(
        [*tool, folder, library, root], cwd=REPO_ROOT, capture_output=True, text=True
    )
    # Not finding a type at all is also something to deal with.
    return (done.stdout or done.stderr).strip()


def add_affects(row: Row) -> None:
    """Compare the newest source with what every codec's upstream.lock recorded."""
    with tempfile.TemporaryDirectory() as root:
        if row.source == "crate":
            data = download(CRATE_FILE.format(row.name, row.latest))
            with tarfile.open(fileobj=io.BytesIO(data)) as archive:
                archive.extractall(root, filter="data")
            library_root = os.path.join(root, f"{row.name}-{row.latest}")
            for folder in row.used_by:
                row.affects[folder] = compare(folder, row.name, library_root)
        elif row.source == "git":
            (url,) = [
                u
                for u in _git_pins()
                if u.rsplit("/", 1)[-1].removesuffix(".git") == row.name
            ]
            clone(url, "", root)
            for folder, crate in watched("crate"):
                if crate in row.used_by:
                    found = crate_folder(root, crate)
                    row.affects[folder] = compare(folder, crate, found)
        elif row.source == "submodule":
            url = dict(list_submodules())[row.name]
            clone(url, "" if row.name in UNTAGGED_SUBMODULES else row.latest, root)
            library = row.name.removeprefix("vendor/")
            for folder, vendor in watched("vendor"):
                if vendor == library:
                    row.affects[folder] = compare(folder, library, root)


# --- Report ---


def render_affects(row: Row) -> list[str]:
    lines = []
    for folder, said in row.affects.items():
        title = f"`{folder}` and {row.name} {row.latest}"
        if said:
            lines += ["", f"<details><summary>{title}</summary>", "", "```"]
            lines += [said.replace("`" * 3, ""), "```", "", "</details>"]
        else:
            lines += ["", f"{title}: nothing to change by hand."]
    return lines


def render_report(rows: list[Row], errors: list[str]) -> str:
    outdated = [r for r in rows if r.outdated]
    lines = ["## Outdated benchmarked implementations", ""]
    if outdated:
        lines += [
            "| Source | Dependency | Pinned | Latest | Used by |",
            "| --- | --- | --- | --- | --- |",
        ]
        lines += [
            f"| {r.source} | `{r.name}` | {r.pinned} | {r.latest} | "
            f"{', '.join(r.used_by) or '—'} |"
            for r in outdated
        ]
        affected = [line for r in outdated for line in render_affects(r)]
        if affected:
            lines += ["", "### What each update would need", *affected]
    else:
        lines.append("Every checked dependency is on its latest release.")
    lines += ["", f"{len(rows)} dependencies checked, {len(outdated)} outdated."]
    if errors:
        lines += ["", "### Lookups that failed", ""]
        lines += [f"- {e}" for e in errors]
    return "\n".join(lines) + "\n"


def _git_pins() -> dict[str, tuple[str, list[str]]]:
    with open(os.path.join(REPO_ROOT, "Cargo.toml"), "rb") as f:
        return git_dependencies(tomllib.load(f))


def run_checks() -> tuple[list[Row], list[str]]:
    jobs: list[tuple[str, Callable[[], Row]]] = [
        (path, partial(check_submodule, path, url))
        for path, url in list_submodules()
        if path not in SKIPPED_SUBMODULES
    ]
    jobs.append((NASM_REPOSITORY, partial(check_nasm, NASM_REPOSITORY)))
    jobs += [
        (name, partial(check_crate, name, version, used_by))
        for (name, version), used_by in sorted(collect_crate_pins().items())
    ]
    jobs += [
        (url, partial(check_git_dependency, url, rev, crates))
        for url, (rev, crates) in sorted(_git_pins().items())
    ]

    rows: list[Row] = []
    errors: list[str] = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = [(pool.submit(check), name) for name, check in jobs]
        for future, name in futures:
            try:
                rows.append(future.result())
            except Exception as e:  # report every failure, never treat it as current
                errors.append(f"`{name}`: {e}")
    return rows, errors


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Report benchmarked implementations with a newer upstream release."
    )
    ap.add_argument("--output", help="also write the markdown report to this file")
    ap.add_argument(
        "--affects", action="store_true", help="also list what each update would need"
    )
    args = ap.parse_args()
    try:
        return run(args.output, args.affects)
    except Exception:
        # An uncaught exception would exit 1, which reads as "outdated".
        traceback.print_exc()
        return 2


def run(output: str | None, affects: bool = False) -> int:
    rows, errors = run_checks()
    for row in rows if affects else []:
        if row.outdated:
            try:
                add_affects(row)
            except Exception as e:
                errors.append(f"`{row.name}` {row.latest}: {e}")
    report = render_report(rows, errors)
    print(report, end="")
    if output:
        with open(output, "w") as f:
            f.write(report)
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(summary, "a") as f:
            f.write(report)
    if os.environ.get("GITHUB_ACTIONS"):
        for r in rows:
            if r.outdated:
                print(f"::warning::{r.name} {r.pinned} -> {r.latest}")

    if errors:
        return 2
    return 1 if any(r.outdated for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
