# Guide for LLMs

Python orchestrator (`./bench`, `bench_lib/`), one small binary per codec (`implementations/`), Astro site (`site/`).

## Answer a question from results

1. `ls results/` and pick a run. Its `study.json` says what was measured, `manifest.json` where.
2. `./bench table results/<run> sizes --style json`. Tables: `sizes`, `lossless`, `speed`, `decoders`, `codecs`, `results`. Styles: `md`, `csv`, `json`.
3. Compare with something other than libjpeg-turbo using `--against <encoder>`, or `--against format` for each format's usual encoder.

When you report a result:

- `sizes` has one row per encoder, metric and exact score. Repeat the `verdict` column: it holds for that metric at that score only. Say if other metrics disagree. Never call something better when it says "no clear difference", "too few images" or "over the time limit".
- Say which dataset, how many photos, which metric and which score. Never average scores over a range, and never treat a score of one metric as a score of another.
- Give size, quality and time together where there is a time. `ms_per_megapixel` is empty if that setting was not timed: say so, and do not take the time of another setting.
- A lossless encoder is only lossless if its `verdict` is "identical".
- Never rank encoders by size at the same quality number. The numbers mean different things.
- Negative percentages mean smaller files.
- `name@tag` is the same encoder with other settings. The `codecs` table says which, and gives the source of each `@recommended`.
- Speeds are valid only for the machine in the manifest. Ignore them if `virtual_machine` is true.
- Mention that `gamut` and this benchmark share an author if gamut is part of the answer.

## Run something

- `./bench run --help`. A quick try: `./bench run --dataset mirrorless-raw-2048 --sample 1 --quick --timing off --output results/try`
- A run continues when started again with the same options and `--output`. Changing code, codecs or options needs a new directory.
- `mise run preview` compares quality and size only. `mise run preflight` checks timings and is needed before `mise run canonical`.
- `--timing all` times every setting instead of only the usual ones, which takes many times longer. It is for a study narrowed down to a few encoders.
- `./bench check results/<run>` before trusting speeds.
- Do not run other heavy work during timings.

## Change something

- `docs/architecture.md` shows the layers and the contracts between them. The design is settled: do not move responsibilities or change a contract unless a maintainer asks.
- Facts about a codec live in its folder in `implementations/`, nowhere else. Do not repeat a codec's name, version or settings in other code or prose; a test looks for that.
- If a build says a library is not what the adapter was written for, read `./bench review <codec>`, deal with every line, then use `--accept`. Never accept only to make the build pass.
- `mise run check` and `mise run test` must pass. Commits follow Conventional Commits; hooks enforce it.
- Numbers shown anywhere come from `bench_lib/analysis/tables.py`. Do not compute them elsewhere.
- After changing a codec's settings, run `./bench review <codec> --accept`, then `./bench docs`. Never edit a generated file.
- A failed measurement is recorded as failed. Never replace it with a placeholder number.
- `mise run bump-gamut [commit]` moves gamut. `mise run check-updates` lists what is out of date.

## Audited code

`.countersign/config.toml` lists code that a person reads and signs. Changing it is allowed and never
blocks a merge, but every change costs a person another review before results are published. After a commit
that does so, the `post-commit` hook names the files. If you did not mean to change them, undo that
part: identical content needs no new review. If you did, carry on, and explain nothing.

Only a person audits. Agents never run `countersign init`, sign or waive, and never edit
`.countersign/signers` or `.countersign/records/`.
