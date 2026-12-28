# Architecture

Each layer uses only the ones above it in this drawing. `tests/test_layers.py` checks the Python part.

```
 libraries      vendor/ (C, C++) · crates.io · gamut (pinned commit)
    │  gate     upstream.lock: a changed setting, default or cited text stops the build
 adapters       implementations/{rust,cpp}/<codec>/ + harness/{rust,cpp}
    │  A        one program per codec: the same command line, and `--describe`
 catalog        bench_lib/catalog/     every codec and its settings, as typed classes
    │
 study          bench_lib/study/       what to measure; core.py is the one we publish
    │  B        study.json
 execution      bench_lib/execution/   plan, build, run, score, time
    │             ▲ bench_lib/datasets/, imageprep.py, colour.py: the photos
    │  C        a run directory: study.json, manifest.json, rows/, timing/
 analysis       bench_lib/analysis/    the only place numbers and verdicts are computed
    │  D        typed tables, and the site's types made from them
 presentation   ./bench (bench_lib/cli.py) · site/ · notebooks/studio.py
```

`paths.py` and `toolchain.py` are small helpers that every layer may use.

A, B, C and D are the contracts between layers. A, B and C carry a version number, and data of another version is refused. `tests/test_contracts.py` holds a snapshot of each, so none changes by accident.

**This design is settled.** Do not move responsibilities between layers or change a contract unless a maintainer asks for it. Updating a codec touches its own folder and generated files, and nothing else.

## What is written by hand

| By hand | What notices when it is out of date |
|---|---|
| Adapter: how each setting maps to the library | The compiler, if one is removed or renamed. The lock, if one is added or changed |
| `codec.toml`: settings left out, each with a reason | The lock: a setting is either wired or left out, and an exclusion must match something |
| `codec.toml`: what the authors recommend and tune on, with a source | The lock, when the cited file changes. For a source on the web, on every new version |
| `study/core.py` | The type checker, against the generated classes |
| `catalog/references.py`, `datasets/*.toml` | The catalog, and checksums |
| Prose | It names no versions and no facts about a codec, so it cannot go stale with one |

Everything else about codecs is generated: `settings.json` and `upstream.lock` in each codec's folder, `bench_lib/catalog/settings.py`, `docs/codecs.md`, `docs/tunables.md`, and `site/src/tables.ts`. `mise run check-generated` fails if one is out of date.

## The lock

`harness/upstream-lock` reads the library's own source and compares the types named in `codec.toml` with what `upstream.lock` recorded: every setting's declaration and its documentation, the functions that hold defaults, and the files we cite. Cargo and CMake both run it, so a difference is a build error that names our line depending on it.

```bash
./bench review zenwebp             # what is different
./bench review zenwebp --accept    # record it, once the adapter and codec.toml are right
```

It cannot see a library that behaves differently while its settings, their documentation and its defaults stay the same.
