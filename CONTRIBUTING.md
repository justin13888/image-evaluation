# Contributing

Corrections matter most here. If we use your codec badly, please say so: name the setting and link to where it is recommended.

## Before you commit

`mise run fix` formats and lints. `mise run check` and `mise run test` must pass. CI runs the same checks through [vibe-check](https://github.com/getkono/vibe-check), set up in `vibe-check.toml`. Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/); a hook checks them.

## Add a codec

Everything about a codec is in one folder, `implementations/cpp/<name>` or `implementations/rust/<name>`. Copy the one of a similar codec.

1. Write the program. The harness in `harness/` provides the command line, so you only write `prepare` and `run`, and list the settings. Offer every public setting that can change the pixels, size or speed of an opaque 8-bit photo, and leave the library's default in place when a setting is not given.
2. Fill in `codec.toml`: which of the library's types hold its settings, which settings are left out and why, and what its authors recommend for photos, with a source.
3. Run `./bench review <name> --accept`. It lists every setting that is neither offered nor left out. Then run `./bench docs`.
4. Add the encoder to `bench_lib/study/core.py`. Decoders are found by themselves. A test fails until every codec is there.
5. Try it: `./bench run --formats <format> --sample 1 --quick --timing off`.

## Correct how we use a codec

A recommendation goes in its `codec.toml`, with a link or the file that says so. It becomes a series of its own, `<encoder>@recommended`, next to the default. All encoders get the same: the default settings, what the authors recommend, and the same time limit.

Every binary accepts the same options:

| Option | Meaning |
|---|---|
| `--input`, `--output` | Files to read and write |
| `--param key=value` | A codec setting; repeatable |
| `--iterations`, `--warmup` | How many times to do the work in one process |
| `--threads` | `1` for one thread, `0` for all cores |
| `--discard` | Do not write the output, only checksum it (for timing) |
| `--describe` | List the settings as JSON |

An unknown setting or a value out of range is an error, never ignored. Memory is allocated and freed in every pass, as it would be in real use.

## Add a dataset

Add `datasets/<name>.toml` with its source, license, checksums, and whether its images may be published. `datasets/mirrorless-raw.toml` is a full example. For photos that should stay on your machine, use `./bench dataset add` instead.

## Keep versions current

`mise run check-updates` lists newer releases. It also reads the newer source and says which of our lines each update would touch. A monthly workflow keeps one issue open with the same report.

## Audits

[countersign](https://github.com/getkono/countersign) records which code a person has read. `.countersign/config.toml` lists that code, in the order to read it. `mise run check-audits` shows what is new or changed since it was signed; nothing is blocked by it.

To audit, once per machine: `countersign init --key ~/.ssh/<key> --user <GitHub login>`. Then run `countersign`, and commit `.countersign/`.
