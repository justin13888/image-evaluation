"""Asks each codec's program and library source what there is to set."""

import json
import subprocess
import tomllib
from pathlib import Path

from bench_lib.catalog.model import Codec, Setting
from bench_lib.paths import PROJECT_ROOT

CONTRACT = 1


def programs(folder: Path, profile: str = "release") -> dict[str, Path]:
    """Codec name to program, for one codec folder."""
    if folder.parent.name == "rust":
        manifest = tomllib.loads((folder / "Cargo.toml").read_text())
        names = [binary["name"] for binary in manifest["bin"]]
        built = Path(PROJECT_ROOT) / "target" / profile
    else:
        operations = ("decode", "encode")
        found = [op for op in operations if (folder / f"{op}.cpp").exists()]
        names = [f"bench-{folder.name}-{operation}" for operation in found]
        built = folder / "build"
    project = tomllib.loads((folder / "codec.toml").read_text())
    name = project.get("name", folder.name)
    return {
        n.removeprefix("bench-").replace(folder.name, name, 1): built / n for n in names
    }


def describe(program: Path) -> list[dict]:
    done = subprocess.run([program, "--describe"], check=True, capture_output=True)
    said = json.loads(done.stdout)
    if said["contract"] != CONTRACT:
        raise RuntimeError(f"{program} was built for another version of this code")
    return said["settings"]


def matches(codec: Codec, program: Path) -> bool:
    """Whether a program was built from the source the catalog describes."""
    said = [Setting.model_validate_json(json.dumps(s)) for s in describe(program)]
    return tuple(said) == codec.settings


def settings_text(folder: Path, profile: str = "release") -> str:
    """What ``settings.json`` should hold."""
    said = {name: describe(p) for name, p in programs(folder, profile).items()}
    return json.dumps(said, indent=1, ensure_ascii=False) + "\n"


def lock(command: str, folder: Path) -> str:
    """What the lock tool says about ``check`` or ``accept``."""
    tool = ["cargo", "run", "--quiet", "--package", "upstream-lock", "--", command]
    done = subprocess.run(
        [*tool, str(folder)], cwd=PROJECT_ROOT, text=True, capture_output=True
    )
    said = (done.stdout + done.stderr).strip()
    if done.returncode and command == "accept":
        raise RuntimeError(said)
    return said or "Nothing changed."
