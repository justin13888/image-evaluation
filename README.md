# image-evaluation

Which image format and encoder makes the smallest photos at the same quality, and what does it cost in speed and memory?

This repository measures JPEG, WebP, AVIF, JPEG XL and PNG [codecs](docs/codecs.md) written in C, C++ and Rust, and builds the site at [imageeval.justinchung.net](https://imageeval.justinchung.net). Only software codecs are covered.

The `gamut` codecs are measured at the commit pinned in [`Cargo.toml`](Cargo.toml), not at a release.

## Run it

You need Linux, [mise](https://mise.jdx.dev/), [Rust](https://rustup.rs/), and a C/C++ toolchain. If something is missing, the first command prints what to install.

```bash
git clone https://github.com/justin13888/image-evaluation && cd image-evaluation
mise trust && mise install
mise run preview      # build everything, then compare quality and size on 2 photos
mise run preflight    # time every codec on 1 photo, and check the timings
mise run canonical    # the full run, for publishing
```

`preview` is for a quick look: few photos, few settings per encoder, and no timing. `preflight` checks that your machine and our harness give believable speeds, for example that a codec known to be fast is not suddenly slow. `canonical` refuses to start until a preflight has passed on the same machine and commit. It also refuses on a virtual machine, a busy one, or one that is saving power.

All can be interrupted. Run the same command again to continue.

## Use the results

```bash
./bench table results/<run>             # file size at the same exact score
./bench table results/<run> speed       # speed and memory
./bench table results/<run> lossless    # lossless file sizes, and whether every pixel survived
./bench table results/<run> decoders    # whether each decoder gives the right pixels
./bench table results/<run> results --style csv    # every encode

mise run site-dev results/<run>         # the site, live
mise run site-build results/<run>       # the site, as static files in site/dist
mise run site-deploy results/<run>      # publish it, after `wrangler login`
pnpm --dir site figure size webp.svg light webp    # one figure for a blog post
```

Tables come as Markdown, CSV or JSON.

## Measure something else

The site shows one study, the same for everyone. To ask your own question, choose the encoders, [settings](docs/tunables.md) and photos yourself:

```bash
uv run marimo run notebooks/studio.py    # choose, run and watch in the browser
./bench run --study my-study.json                         # the same, without a browser
```

Only the usual setting of each encoder is timed carefully. To see the time of every point in the charts, narrow the study down to a few encoders in the notebook and choose "Every setting", or add `--timing all`. For all encoders that takes many hours.

The notebook writes a `study.json`, shows results while they come in, opens earlier runs, and exports a report as one HTML file. Only the codecs your study names are built.

## Use your own photos

```bash
./bench dataset add ~/Pictures/raws --name mine    # RAW, or 8-bit PNG, TIFF or JPEG
./bench run --dataset mine
```

Your photos stay on your machine. Results name them by a hash, location data is never read, and the site never contains the pictures. `./bench dataset list` shows the built-in datasets and their licenses.

## Split a run over several machines

Give every part the same options and a shared `--output`. Run it once more without `--shard` to combine them. All machines need the same CPU model, because codecs are compiled for it. Quality results do not depend on how a run was split. Speed is only measured in that last step, so do it on a machine with nothing else running.

```bash
./bench run --dataset mirrorless-raw-2048 --output results/big --shard 1/8
./bench run --dataset mirrorless-raw-2048 --output results/big
```

On SLURM, [`scripts/shards.sbatch`](scripts/shards.sbatch) is a starting point.

## Learn more

- [METHODOLOGY.md](METHODOLOGY.md): how we measure, and what the results cannot tell you
- [CONTRIBUTING.md](CONTRIBUTING.md): add a codec or a dataset, or fix one we use badly
- [AGENTS.md](AGENTS.md): a short guide for LLMs

MIT licensed. Datasets and [codecs](docs/codecs.md) have their own licenses. Some codecs are under the AGPL, which then also covers our program for that codec if you distribute it. We distribute none.
