# Contributing

Corrections matter most here. If we use your codec badly, please say so: name the setting and link to where it is recommended.

## Before you commit

`mise run fix` formats and lints. `mise run check` and `mise run test` must pass. CI runs the same checks through [vibe-check](https://github.com/getkono/vibe-check), set up in `vibe-check.toml`. Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/); a hook checks them.

## Add a codec

1. Write a binary in `implementations/cpp/<name>` or `implementations/rust/<name>`. The harness in `harness/` provides the command line, so you only write `prepare` and `run`.
2. Add it to `bench_lib/catalog/registry.py`, and its settings to `bench_lib/catalog/schemas.py`. Use the codec's own defaults, and say why when you do not.
3. If its authors say what they tune for, add that to `bench_lib/analysis/targets.py` with a link.
4. Run `./bench docs`, then try it: `./bench run --formats <format> --sample 1 --quick --perf off`.

Every binary accepts the same options:

| Option | Meaning |
|---|---|
| `--input`, `--output` | Files to read and write |
| `--param key=value` | A codec setting; repeatable |
| `--iterations`, `--warmup` | How many times to do the work in one process |
| `--threads` | `1` for one thread, `0` for all cores |
| `--discard` | Do not write the output, only checksum it (for timing) |

Memory is allocated and freed in every pass, as it would be in real use.

## Add a dataset

Add `datasets/<name>.toml` with its source, license, checksums, and whether its images may be published. `datasets/mirrorless-raw.toml` is a full example. For photos that should stay on your machine, use `./bench dataset add` instead.

## Keep versions current

`mise run check-updates` lists newer releases. A monthly workflow keeps one issue open with the same list.

## Audits

[countersign](https://github.com/getkono/countersign) records which code a person has read. `.countersign/config.toml` lists that code, in the order to read it. `mise run check-audits` shows what is new or changed since it was signed; nothing is blocked by it.

To audit, once per machine: `countersign init --key ~/.ssh/<key> --user <GitHub login>`. Then run `countersign`, and commit `.countersign/`.
