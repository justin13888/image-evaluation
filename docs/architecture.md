# Architecture

Each layer uses only the ones above it in this drawing. `tests/test_layers.py` checks the Python part.

```
 codecs         vendor/ (C, C++) · crates.io · gamut (pinned commit)
    │
 adapters       implementations/{rust,cpp}/<codec>/ + harness/{rust,cpp}
    │           one small program per codec, all with the same command line
 catalog        bench_lib/catalog/     which codecs there are, and their settings
    │
 study          bench_lib/study/       what to measure
    │
 execution      bench_lib/execution/   plan, build, run, score, time
    │             ▲ bench_lib/datasets/, imageprep.py, colour.py: the photos
    │           → a run directory in results/
 analysis       bench_lib/analysis/    the only place numbers and verdicts are computed
    │
 presentation   ./bench (bench_lib/cli.py) · site/
```

`console.py`, `paths.py` and `toolchain.py` are small helpers that every layer may use.
