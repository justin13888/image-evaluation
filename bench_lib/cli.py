"""The commands of ./bench."""

import glob
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Annotated, Literal, Optional, Union

import tyro
from colorama import Fore, Style
from pydantic import BaseModel, Field

from bench_lib.analysis import export, sanity, tables
from bench_lib.catalog.model import ImageFormat
from bench_lib.catalog.registry import find_implementation_by_name
from bench_lib.datasets import registry
from bench_lib.execution import host
from bench_lib.execution.build import build_project, build_projects
from bench_lib.paths import PROJECT_ROOT
from bench_lib.study.options import RunArgs


class CleanArgs(BaseModel):
    """Clean build artifacts."""

    yes: Annotated[
        bool,
        tyro.conf.arg(
            aliases=["-y"],
        ),
        tyro.conf.FlagCreatePairsOff,
        Field(description="Skip confirmation prompt"),
    ] = False


class CompileArgs(BaseModel):
    """Compile the project."""

    implementations: Annotated[
        Optional[list[str]],
        Field(description="List of implementations to compile."),
    ] = None
    only: Annotated[
        Optional[Literal["cpp", "rust"]],
        Field(description="Compile only the codecs built with this language."),
    ] = None


class DatasetListArgs(BaseModel):
    """List every dataset: what it is, its license, and whether images may be published."""


class DatasetSetupArgs(BaseModel):
    """Download, verify and prepare datasets. A run does this by itself too."""

    names: Annotated[
        tyro.conf.Positional[list[str]],
        Field(description="Datasets to prepare"),
    ]
    force: Annotated[
        bool,
        tyro.conf.FlagCreatePairsOff,
        Field(description="Fetch or generate again even if already present"),
    ] = False


class DatasetAddArgs(BaseModel):
    """Make a dataset from a folder of your own photos (RAW, or PNG/TIFF/JPEG).

    It stays on this machine. Results name images by a hash, GPS and other
    personal metadata are never read, and the pictures themselves are kept out of
    anything published unless you pass --publish-images."""

    folder: tyro.conf.Positional[Path]
    name: Annotated[str, Field(description="Lowercase name for the dataset")]
    license: Annotated[str, Field(description="Shown with the results")] = "Private"
    publish_images: Annotated[
        bool,
        tyro.conf.FlagCreatePairsOff,
        Field(description="Allow these pictures to be published"),
    ] = False


class DocsArgs(BaseModel):
    """Generate (or verify) the per-implementation tunables overview, the
    high-level view of every impl's knobs/variants/skips synthesized from
    TUNABLE_SCHEMAS. Writes docs/tunables.md."""

    check: Annotated[
        bool,
        tyro.conf.FlagCreatePairsOff,
        Field(
            description="Verify docs/tunables.md matches the schemas instead of "
            "writing it; exit non-zero on drift (for CI)."
        ),
    ] = False


class TableArgs(BaseModel):
    """Print results as a table, for a spreadsheet, a script or an LLM.

    sizes: how much smaller each lossy encoder is at equal quality.
    lossless: total size of each lossless setting.
    speed: speed and peak memory of each codec.
    decoders: whether each decoder gives the right pixels.
    results: one line per encode."""

    run: Annotated[tyro.conf.Positional[str], Field(description="Run directory")]
    table: Annotated[
        tyro.conf.Positional[
            Literal["sizes", "lossless", "speed", "decoders", "results"]
        ],
        Field(description="Which table"),
    ] = "sizes"
    style: Annotated[
        Literal["md", "csv", "json"], Field(description="Output format")
    ] = "md"
    against: Annotated[
        str,
        Field(
            description="For sizes: the encoder to compare with, or 'format' for "
            "the usual encoder of each format."
        ),
    ] = "libjpeg-turbo-encode"


class CheckArgs(BaseModel):
    """Look for signs that a run measured something other than the codecs.

    Prints what looks wrong and why, and fails if anything does."""

    run: Annotated[tyro.conf.Positional[str], Field(description="Run directory")]


class ReadyArgs(BaseModel):
    """Check whether this machine is ready for a canonical run, and say why not."""


class ExportArgs(BaseModel):
    """Write a run's tables into the site, ready to build."""

    run: Annotated[tyro.conf.Positional[str], Field(description="Run directory")]
    site: Annotated[str, Field(description="Site directory")] = "site"


CliEntry = Union[
    Annotated[RunArgs, tyro.conf.subcommand(name="run")],
    Annotated[TableArgs, tyro.conf.subcommand(name="table")],
    Annotated[ExportArgs, tyro.conf.subcommand(name="export")],
    Annotated[CheckArgs, tyro.conf.subcommand(name="check")],
    Annotated[ReadyArgs, tyro.conf.subcommand(name="ready")],
    Annotated[CleanArgs, tyro.conf.subcommand(name="clean")],
    Annotated[CompileArgs, tyro.conf.subcommand(name="compile")],
    Annotated[
        Union[
            Annotated[DatasetListArgs, tyro.conf.subcommand(name="list")],
            Annotated[DatasetSetupArgs, tyro.conf.subcommand(name="setup")],
            Annotated[DatasetAddArgs, tyro.conf.subcommand(name="add")],
        ],
        tyro.conf.subcommand(name="dataset"),
    ],
    Annotated[DocsArgs, tyro.conf.subcommand(name="docs")],
]


def run_compile(args: CompileArgs):
    """Compile the project."""
    print("🔨 Compiling project...")
    if not args.implementations:
        # Build all implementations
        build_projects(list(ImageFormat), args.only)
    else:
        for name in args.implementations:
            # Find implementation by name
            impl = find_implementation_by_name(name)
            if not impl:
                raise RuntimeError(f"\nError: Implementation '{name}' not found")
            build_project(impl)

    pass


def run_table(args: TableArgs) -> None:
    rows = tables.load(args.run)
    if args.table == "sizes":
        against = None if args.against == "format" else args.against
        table = tables.sizes(rows, reference=against)
    elif args.table == "speed":
        table = tables.speed(args.run)
    elif args.table == "lossless":
        table = tables.lossless(rows)
    elif args.table == "decoders":
        table = tables.decoders(rows)
    else:
        table = tables.results(rows)
    print(tables.render(table, args.style))


def run_check(args: CheckArgs) -> None:
    findings = sanity.check(args.run)
    timed = bool(tables.speed(args.run))
    if findings:
        print(f"{len(findings)} thing(s) to look at in {args.run}:")
        for finding in findings:
            print(f"  - {finding}")
        sys.exit(1)
    print(f"✓ Nothing in {args.run} looks wrong")
    if timed:
        host.record_pass(args.run)
    else:
        print("  Speed was not measured, so this does not clear a canonical run")


def run_ready(args: ReadyArgs) -> None:
    problems = host.problems()
    if problems:
        print("Not ready for a canonical run:")
        for problem in problems:
            print(f"  - {problem}")
        sys.exit(1)
    print("✓ Ready for a canonical run")


def run_export(args: ExportArgs) -> None:
    export.write(args.run, args.site)
    print(f"✓ {args.run} written into {args.site}")


def run_dataset_list(_args: DatasetListArgs) -> None:
    for name, dataset in registry.datasets().items():
        manifest = dataset.manifest
        images = (
            "images may be published" if manifest.publish_images else "numbers only"
        )
        print(f"{name}\n    {dataset.description}\n    {manifest.license}; {images}")


def run_dataset_setup(args: DatasetSetupArgs) -> None:
    for name in args.names:
        print(f"✓ {name}: {registry.setup(name, args.force)} images ready")


def run_dataset_add(args: DatasetAddArgs) -> None:
    from bench_lib.datasets.add import add_dataset

    path, skipped = add_dataset(
        args.folder, args.name, args.publish_images, args.license
    )
    for reason in skipped:
        print(f"  Skipped {reason}")
    print(f"✓ Wrote {path}. Use it with: ./bench run -d {args.name}")


def run_docs(args: DocsArgs) -> None:
    """Generate (or --check) docs/tunables.md from the tunable schemas.

    The overview is synthesized from `TUNABLE_SCHEMAS` (the single in-code source
    of truth), so `--check` (used in CI / tests) fails if the committed file has
    drifted from the schemas — keeping the high-level overview honest."""
    from bench_lib.catalog.document import render_tunables_markdown

    path = os.path.join(PROJECT_ROOT, "docs", "tunables.md")
    content = render_tunables_markdown()
    if args.check:
        current = None
        if os.path.exists(path):
            with open(path) as f:
                current = f.read()
        if current != content:
            print(
                f"{Fore.RED}✗ {path} is out of date.{Style.RESET_ALL} "
                "Run './bench docs' to regenerate it."
            )
            sys.exit(1)
        print(f"{Fore.GREEN}✓ {path} is up to date.{Style.RESET_ALL}")
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(content)
    print(f"{Fore.GREEN}✓ Wrote {path}{Style.RESET_ALL}")


def run_clean(args: CleanArgs):
    """Clean build artifacts."""
    print("🧹 Cleaning project...\n")

    # cargo clean
    print("Run cargo clean...")
    subprocess.run(["cargo", "clean"], check=True)

    # Delete implementations/cpp/**/build
    print("Delete implementations/cpp/**/build...")
    build_dirs = glob.glob("implementations/cpp/*/build")
    for build_dir in build_dirs:
        print(f"  Deleting {build_dir}...")
        shutil.rmtree(build_dir, ignore_errors=True)

    # Delete vendor build artifacts
    for d in ["vendor/build", "vendor/install"]:
        if os.path.exists(d):
            print(f"  Deleting {d}...")
            shutil.rmtree(d, ignore_errors=True)

    # Delete result directory
    if os.path.exists("results"):
        # Ask for confirmation
        if not args.yes:
            confirm = input("Delete results directory? (y/N): ")
            if confirm.lower() != "y":
                return

        print("Delete results directory...")
        shutil.rmtree("results")
    else:
        print("Skipping: Results directory does not exist.")
