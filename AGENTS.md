# Guide for LLMs

Python orchestrator (`./bench`, `bench_lib/`), one small binary per codec (`implementations/`), Astro site (`site/`).

## Answer a question from results

1. `ls results/` and pick a run. `manifest.json` in its `quality/` folder says what was run and where.
2. `./bench table results/<run> sizes --style json`. Tables: `sizes`, `lossless`, `speed`, `decoders`, `results`. Styles: `md`, `csv`, `json`.
3. Compare with something other than libjpeg-turbo using `--against <encoder>`, or `--against format` for each format's usual encoder.

When you report a result:

- Repeat the `verdict` column. Never call something better when it says "no clear difference" or "too few images".
- Say which dataset, how many photos, and which quality range. `judged_by` names the metrics that had to agree.
- A lossless encoder is only lossless if its `verdict` is "identical".
- Never rank encoders by size at the same quality number. The numbers mean different things.
- Negative percentages mean smaller files.
- `name@tag` is the same encoder with another setting. `docs/tunables.md` explains each tag.
- Speeds are valid only for the machine in the manifest. Ignore them if `virtual_machine` is true.
- Mention that `gamut` and this benchmark share an author if gamut is part of the answer.

## Run something

- `./bench run --help`. A quick try: `./bench run --dataset mirrorless-raw-2048 --sample 1 --quick --perf off --output results/try`
- A run continues when started again with the same options and `--output`. Changing code, codecs or options needs a new directory.
- `mise run preview` compares quality and size only. `mise run preflight` checks timings and is needed before `mise run canonical`.
- `./bench check results/<run>` before trusting speeds.
- Do not run other heavy work during timings.

## Change something

- `docs/architecture.md` shows the layers. Each imports only the ones before it, and `tests/test_layers.py` checks that.
- `mise run check` and `mise run test` must pass. Commits follow Conventional Commits; hooks enforce it.
- Numbers shown anywhere come from `bench_lib/analysis/tables.py`. Do not compute them elsewhere.
- After changing settings in `bench_lib/catalog/schemas.py`, run `./bench docs`.
- A failed measurement is recorded as failed. Never replace it with a placeholder number.
- `mise run bump-gamut [commit]` moves gamut. `mise run check-updates` lists what is out of date.

## Audited code

`.countersign/config.toml` lists code that a person reads and signs. Changing it is allowed and never
blocks a merge, but every change costs a person another review before results are published. After a commit
that does so, the `post-commit` hook names the files. If you did not mean to change them, undo that
part: identical content needs no new review. If you did, carry on, and explain nothing.

Only a person audits. Agents never run `countersign init`, sign or waive, and never edit
`.countersign/signers` or `.countersign/records/`.
