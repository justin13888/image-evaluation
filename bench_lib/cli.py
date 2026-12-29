"""The commands of ./bench."""

import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Literal

import tyro
from pydantic import BaseModel, Field

from bench_lib.analysis import export, sanity, tables
from bench_lib.catalog import document, generate, review
from bench_lib.catalog.model import ImageFormat
from bench_lib.catalog.registry import CODECS, PROJECTS
from bench_lib.datasets import registry
from bench_lib.execution import build, host
from bench_lib.execution.rundir import RunDir
from bench_lib.execution.run import How, run_study
from bench_lib.paths import PROJECT_ROOT
from bench_lib.study.model import Scaling, Study, Timing

ROOT = Path(PROJECT_ROOT)
Flag = tyro.conf.FlagCreatePairsOff
Positional = tyro.conf.Positional


class Command(BaseModel):
    def run(self) -> None:
        raise NotImplementedError


class Run(Command):
    """Measure a study. Without --study, the core study that is published.

    Stop it with Ctrl-C and start it again with the same options and --output: it goes
    on where it was."""

    study: Annotated[
        Path | None,
        Field(description="A study.json, from notebooks/studio.py or an earlier run"),
    ] = None
    dataset: Annotated[
        str | None,
        Field(description="Other photos than the study says. See `dataset list`"),
    ] = None
    sample: Annotated[int | None, Field(description="Only this many photos")] = None
    formats: Annotated[
        list[ImageFormat] | None,
        tyro.conf.EnumChoicesFromValues,
        Field(description="Only these formats"),
    ] = None
    quick: Annotated[
        bool, Flag, Field(description="Fewer settings, and no speed series")
    ] = False
    timing: Annotated[
        Literal["study", "off", "usual", "all"],
        Field(
            description="What to time carefully, after measuring quality and size. `all` "
            "is every setting, and takes many times longer than `usual`"
        ),
    ] = "study"
    scaling: Annotated[
        bool, Flag, Field(description="Also: how time grows with the size of a photo")
    ] = False
    effort: Annotated[
        bool, Flag, Field(description="Also: every speed of the lossy encoders")
    ] = False
    output: Annotated[
        str | None, Field(description="Run directory. Default: a new one in results/")
    ] = None
    jobs: Annotated[
        int | None,
        Field(description="Workers for quality and size. Default: as many as fit"),
    ] = None
    shard: Annotated[
        str,
        Field(description="Only a part of the quality measurements, such as 2/8"),
    ] = "1/1"
    skip_build: Annotated[bool, Flag, Field(description="Everything is built")] = False
    keep_files: Annotated[
        bool, Flag, Field(description="Keep encoded and decoded files")
    ] = False
    pin_cores: Annotated[bool, Field(description="Give each worker its own core")] = (
        True
    )

    def made(self) -> Study:
        """The study with the other options applied."""
        # Here, so that `review` works while the core study names a setting that is gone.
        from bench_lib.study.core import core, core_effort

        study = Study.load(self.study) if self.study else core()
        changes = {}
        if self.dataset:
            changes["dataset"] = self.dataset
        if self.sample:
            changes["photos"] = self.sample
        if self.timing == "off":
            changes["timing"] = None
        elif self.timing != "study":
            changes["timing"] = (study.timing or Timing()).model_copy(
                update={"which": self.timing}
            )
        if self.scaling:
            changes["scaling"] = study.scaling or Scaling()
        if self.effort:
            changes["effort"] = study.effort or core_effort()
        study = study.model_copy(update=changes)
        if self.formats:
            study = study.only(self.formats)
        return study.quick() if self.quick else study

    def run(self) -> None:
        how = How(
            self.output,
            self.jobs,
            self.shard,
            self.skip_build,
            self.keep_files,
            self.pin_cores,
        )
        folder = run_study(self.made(), how)
        if any(r["error"] and not r["slow"] for r in RunDir(folder).rows()):
            sys.exit(1)


class Table(Command):
    """Print results as a table, for a spreadsheet, a script or an LLM.

    sizes: how much smaller each lossy encoder is at exact scores of each metric.
    lossless: total size and encoding time of each lossless setting.
    speed: speed and peak memory of each codec.
    decoders: whether each decoder gives the right pixels.
    results: one line per encode."""

    folder: Annotated[Positional[Path], Field(description="Run directory")]
    table: Annotated[Positional[tables.Name], Field(description="Which table")] = (
        "sizes"
    )
    style: Annotated[
        Literal["md", "csv", "json"], Field(description="Output format")
    ] = "md"
    against: Annotated[
        str,
        Field(
            description="For sizes: the encoder to compare with, or 'format' for the "
            "usual encoder of each format"
        ),
    ] = tables.OVERALL_REFERENCE

    def run(self) -> None:
        against = None if self.against == "format" else self.against
        print(tables.render(tables.make(self.folder, self.table, against), self.style))


class Export(Command):
    """Write a run's tables into the site, ready to build."""

    folder: Annotated[Positional[Path], Field(description="Run directory")]
    site: Annotated[Path, Field(description="Site directory")] = Path("site")

    def run(self) -> None:
        export.write(self.folder, self.site)
        print(f"✓ {self.folder} written into {self.site}")


class Check(Command):
    """Look for signs that a run measured something other than the codecs.

    Prints what looks wrong and why, and fails if anything does."""

    folder: Annotated[Positional[Path], Field(description="Run directory")]

    def run(self) -> None:
        if findings := sanity.check(self.folder):
            print(f"{len(findings)} thing(s) to look at in {self.folder}:")
            print("\n".join(f"  - {finding}" for finding in findings))
            sys.exit(1)
        print(f"✓ Nothing in {self.folder} looks wrong")
        if tables.speed(self.folder):
            host.record_pass(self.folder)
        else:
            print("  Speed was not measured, so this does not clear a canonical run")


class Ready(Command):
    """Check whether this machine is ready for a canonical run, and say why not."""

    def run(self) -> None:
        if problems := host.problems():
            print("Not ready for a canonical run:")
            print("\n".join(f"  - {problem}" for problem in problems))
            sys.exit(1)
        print("✓ Ready for a canonical run")


class Compile(Command):
    """Build codecs, by default all of them."""

    projects: Annotated[
        Positional[tuple[str, ...]],
        Field(description="Folders in implementations/, such as libwebp"),
    ] = ()
    only: Annotated[
        Literal["cpp", "rust"] | None,
        Field(description="Only the codecs built with this language"),
    ] = None

    def run(self) -> None:
        if unknown := set(self.projects) - PROJECTS.keys():
            raise ValueError(f"no such codec: {', '.join(sorted(unknown))}")
        codecs = [
            codec
            for codec in CODECS.values()
            if (not self.projects or codec.project in self.projects)
            and self.only in (None, codec.build)
        ]
        build.build(codecs)
        build.check_built(codecs)
        if self.only != "cpp" and not self.projects:
            build.install_iqa_cli()


class Review(Command):
    """Look at what changed in a library, and accept it once you have dealt with it.

    A build stops when a library's settings, their documentation or their defaults are
    not those in the codec's upstream.lock. This shows what is different. Change the
    code or codec.toml as needed, then run it with --accept."""

    project: Annotated[Positional[str], Field(description="Folder in implementations/")]
    accept: Annotated[
        bool, Flag, Field(description="Record the library as it is now")
    ] = False

    def run(self) -> None:
        (folder,) = (ROOT / "implementations").glob(f"*/{self.project}")
        print(review.lock("accept" if self.accept else "check", folder))
        if self.accept:
            build.build_folders([folder])
            (folder / "settings.json").write_text(review.settings_text(folder))
            # In a new process, which reads the new settings.
            subprocess.run([ROOT / "bench", "docs"], check=True)


class Docs(Command):
    """Write everything that is generated from the codec folders."""

    check: Annotated[
        bool, Flag, Field(description="Only say whether it is up to date")
    ] = False

    def run(self) -> None:
        stale = []
        for path, make in GENERATED.items():
            wanted = make()
            if (ROOT / path).exists() and (ROOT / path).read_text() == wanted:
                continue
            stale.append(path)
            if not self.check:
                (ROOT / path).write_text(wanted)
        if stale and self.check:
            print(f"Out of date: {', '.join(stale)}. Run ./bench docs")
            sys.exit(1)
        print(f"✓ Wrote {', '.join(stale)}" if stale else "✓ Everything is up to date")


GENERATED: dict[str, Callable[[], str]] = {
    "bench_lib/catalog/settings.py": generate.render,
    "docs/codecs.md": document.codecs,
    "docs/tunables.md": document.settings,
    "site/src/tables.ts": export.typescript,
}


class Clean(Command):
    """Delete everything that was built. Results and photos stay."""

    def run(self) -> None:
        subprocess.run(["cargo", "clean"], check=True, cwd=ROOT)
        built = [*(ROOT / "implementations").glob("cpp/*/build")]
        for folder in [*built, ROOT / "vendor/build", ROOT / "vendor/install"]:
            print(f"Deleting {folder}")
            shutil.rmtree(folder, ignore_errors=True)


class DatasetList(Command):
    """List every dataset: what it is, its license, and whether images may be published."""

    def run(self) -> None:
        for name, dataset in registry.datasets().items():
            public = dataset.manifest.publish_images
            images = "images may be published" if public else "numbers only"
            print(f"{name}\n    {dataset.description}")
            print(f"    {dataset.manifest.license}; {images}")


class DatasetSetup(Command):
    """Download, verify and prepare datasets. A run does this by itself too."""

    names: Annotated[Positional[list[str]], Field(description="Datasets to prepare")]
    force: Annotated[
        bool, Flag, Field(description="Fetch or generate again even if present")
    ] = False

    def run(self) -> None:
        for name in self.names:
            print(f"✓ {name}: {registry.setup(name, self.force)} images ready")


class DatasetAdd(Command):
    """Make a dataset from a folder of your own photos (RAW, or PNG/TIFF/JPEG).

    It stays on this machine. Results name images by a hash, GPS and other
    personal metadata are never read, and the pictures themselves are kept out of
    anything published unless you pass --publish-images."""

    folder: Positional[Path]
    name: Annotated[str, Field(description="Lowercase name for the dataset")]
    license: Annotated[str, Field(description="Shown with the results")] = "Private"
    publish_images: Annotated[
        bool, Flag, Field(description="Allow these pictures to be published")
    ] = False

    def run(self) -> None:
        from bench_lib.datasets.add import add_dataset

        path, skipped = add_dataset(
            self.folder, self.name, self.publish_images, self.license
        )
        print("\n".join(f"  Skipped {reason}" for reason in skipped))
        print(f"✓ Wrote {path}. Use it with: ./bench run --dataset {self.name}")


def _named(name: str) -> object:
    return tyro.conf.subcommand(name=name)


AnyCommand = (
    Annotated[Run, _named("run")]
    | Annotated[Table, _named("table")]
    | Annotated[Export, _named("export")]
    | Annotated[Check, _named("check")]
    | Annotated[Ready, _named("ready")]
    | Annotated[Compile, _named("compile")]
    | Annotated[Review, _named("review")]
    | Annotated[Docs, _named("docs")]
    | Annotated[Clean, _named("clean")]
    | Annotated[
        Annotated[DatasetList, _named("list")]
        | Annotated[DatasetSetup, _named("setup")]
        | Annotated[DatasetAdd, _named("add")],
        _named("dataset"),
    ]
)


def main() -> None:
    command: Command = tyro.cli(AnyCommand, prog="bench")
    try:
        command.run()
    except KeyboardInterrupt:
        sys.exit("Stopped. Start it again with the same --output to go on.")
    except (RuntimeError, ValueError, OSError, subprocess.SubprocessError) as error:
        sys.exit(f"Error: {error}")
