"""What passes between layers, as a snapshot. A difference means that saved studies, runs
or programs may no longer fit. If that is intended, raise the contract's number and run
``UPDATE_CONTRACTS=1 pytest tests/test_contracts.py``."""

import json
import os
from pathlib import Path

import pytest

from bench_lib.catalog import review
from bench_lib.catalog.model import Setting
from bench_lib.execution import rundir
from bench_lib.execution.task import Row
from bench_lib.study import model

SNAPSHOTS = Path(__file__).parent / "contracts"


def _study() -> dict:
    """The shape of a study, without the codecs' own settings, which may change."""
    schema = model.Study.model_json_schema()
    codecs = {
        name
        for name, found in schema["$defs"].items()
        if "codec" in found.get("properties", {})
    }
    schema["$defs"] = {k: v for k, v in schema["$defs"].items() if k not in codecs}
    schema["$defs"]["Series"]["properties"]["settings"] = "one class per codec"
    return _without_prose(schema)


def _without_prose(schema):
    if isinstance(schema, dict):
        return {
            key: _without_prose(value)
            for key, value in schema.items()
            if not (key == "description" and isinstance(value, str))
        }
    if isinstance(schema, list):
        return [_without_prose(value) for value in schema]
    return schema


CONTRACTS = {
    "program": lambda: {
        "contract": review.CONTRACT,
        "setting": _without_prose(Setting.model_json_schema()),
    },
    "study": lambda: {"contract": model.CONTRACT, "study": _study()},
    "run": lambda: {
        "contract": rundir.CONTRACT,
        "row": {name: str(hint) for name, hint in Row.__annotations__.items()},
    },
}


@pytest.mark.parametrize("name", CONTRACTS)
def test_contracts_do_not_change_by_accident(name):
    path = SNAPSHOTS / f"{name}.json"
    now = json.loads(json.dumps(CONTRACTS[name](), sort_keys=True))
    if os.environ.get("UPDATE_CONTRACTS"):
        SNAPSHOTS.mkdir(exist_ok=True)
        path.write_text(json.dumps(now, indent=1, sort_keys=True) + "\n")
    assert now == json.loads(path.read_text())
