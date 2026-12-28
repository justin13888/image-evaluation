# Codecs we test

We include modern formats and their most competitive implementations.

> **Note:** HEIF is excluded due to licensing constraints and lack of competitive open implementations.

## JPEG

| Implementation    | Language | Notes                                                                                                                       |
| :---------------- | :------- | :-------------------------------------------------------------------------------------------------------------------------- |
| **libjpeg-turbo** | C        | Industry standard, SIMD-optimized                                                                                           |
| **mozjpeg**       | C        | *Optimized for compression ratio, not speed.* Included for completeness; expect slower encode times by design.              |
| **jpegli**        | C++      | Google's perceptually-tuned JPEG encoder from [google/jpegli](https://github.com/google/jpegli) (it left libjxl in v0.12). It has no releases, so the `vendor/jpegli` submodule is pinned to a commit. Encoder only.   |
| **jpeg-decoder**  | Rust     | Pure Rust JPEG decoder used in [image-rs](https://github.com/image-rs/image)                                                |
| **zune-jpeg**     | Rust     | Pure-Rust JPEG decoder used in [zune-image](https://github.com/etemesi254/zune-image)                                       |
| **jpeg-encoder**  | Rust     | Pure-Rust JPEG encoder used in [zune-image](https://github.com/etemesi254/zune-image). AVX2 (SIMD) feature flag is enabled. |
| **image-jpeg**    | Rust     | JPEG encoder from the `image` crate (`image::codecs::jpeg::JpegEncoder`). Encoder-only; no progressive or subsampling control. |
| **gamut-jpeg**    | Rust     | Pure-Rust codec from [visualcommons/gamut](https://github.com/visualcommons/gamut) (see [disclosure](../METHODOLOGY.md#disclosure)). Encoder with jpegli-style adaptive quantization (base), a `trellis` series and an `xyb` series; decoder. |
| **zenjpeg**       | Rust     | Pure-Rust [jpegli](https://github.com/google/jpegli) port from [imazen/zenjpeg](https://github.com/imazen/zenjpeg). **AGPL-3.0.** Encoder (quality/progressive/subsampling) and decoder (decoder is prerelease). |

## PNG

| Implementation | Language | Notes                                     |
| :------------- | :------- | :---------------------------------------- |
| **libpng**     | C        | Reference implementation                  |
| **spng**       | C        | "Simple PNG", speed-optimized. *Encoder does not expose a compression-level control.* |
| **png**        | Rust     | Standard `image-rs` crate                 |
| **zune-png**   | Rust     | Highly optimized pure Rust implementation |
| **gamut-png**  | Rust     | Pure-Rust lossless codec from [visualcommons/gamut](https://github.com/visualcommons/gamut) (see [disclosure](../METHODOLOGY.md#disclosure)). Encoder swept over its four effort presets; decoder. |
| **zenpng**     | Rust     | Pure-Rust lossless codec from [imazen/zenpng](https://github.com/imazen/zenpng). **AGPL-3.0.** Encoder + decoder; swept over its 0–200 compression-effort axis (`zopfli` feature off, so the multi-minute high-effort presets are excluded from the sweep). |
| **oxipng**     | Rust     | Lossless PNG optimizer from [oxipng/oxipng](https://github.com/oxipng/oxipng) (**MIT**). Encoder-only; built single-threaded (`parallel` feature off) and encodes optimized PNGs directly from raw pixels, swept over its optimization-level axis (`-o 0..6`, `max`). Zopfli backend and Adam7 interlacing are `--full`-only variants. |

## WEBP

| Implementation | Language | Notes                         |
| :------------- | :------- | :---------------------------- |
| **libwebp**    | C        | Reference implementation      |
| **image-webp** | Rust     | *Lossless-only (crate limitation) — no quality axis; contributes a single lossless operating point to the compression-efficiency view.* |
| **gamut-webp** | Rust     | Pure-Rust WebP from [visualcommons/gamut](https://github.com/visualcommons/gamut) (see [disclosure](../METHODOLOGY.md#disclosure)). Lossy VP8 and lossless VP8L (separate `gamut-webp-lossless` series) encoders; decoder. |
| **zenwebp**    | Rust     | Pure-Rust WebP from [imazen/zenwebp](https://github.com/imazen/zenwebp). **AGPL-3.0.** Lossy VP8 (quality + method) and lossless VP8L (separate `zenwebp-lossless` series) encoders, plus a decoder. |

## AVIF

| Implementation | Language | Notes                                     |
| :------------- | :------- | :---------------------------------------- |
| **libavif**    | C        | Reference (AOM/dav1d backend). The encoder's base series pins libaom `tune=iq` (libavif's default for lossy stills on libaom ≥ 3.13); `tune-ssim` runs by default and `tune-ssimulacra2` / `tune-psnr` under `--full`. Only `iq` uses libavif's IQ quality→QP table, so compare tunes as RD curves, not at equal `quality`. |
| **dav1d**      | C/Asm    | Decoder via libavif (dav1d backend)       |
| **libgav1**    | C++      | Decoder via libavif (libgav1 backend)     |
| **SVT-AV1**    | C        | Encoder via libavif (SVT-AV1 backend). The base series uses its own default tune (PSNR); `tune-iq` is its still-image mode. |
| **rav1e**      | Rust     | Encoder. *Film grain synthesis not yet implemented (tracked as a TODO).* |
| **gamut-avif** | Rust     | Pure-Rust AVIF from [visualcommons/gamut](https://github.com/visualcommons/gamut) (see [disclosure](../METHODOLOGY.md#disclosure)). Encoder with its own defaults (4:2:0, effort 2); decoder. Version 3.0.0 plus later unreleased work, at the commit pinned in `Cargo.toml`. *Its public API is not frozen yet.* The decoder's AV1 output matches libavif's, but its RGB conversion is its own and can differ by one level in a few samples; the report lists that difference separately. |
| **rav1d**      | Rust     | Decoder (Rust port of dav1d). *Drop-in dav1d replacement; linked at binary level.* |

## JPEG XL

| Implementation  | Language | Notes                    |
| :-------------- | :------- | :----------------------- |
| **libjxl**      | C++      | Reference implementation |
| **jxl-oxide**   | Rust     | Pure Rust decoder        |
| **jxl-rs**      | Rust     | libjxl's official Rust decoder (vendored submodule) |
| **gamut-jxl**   | Rust     | Encoder from [visualcommons/gamut](https://github.com/visualcommons/gamut) (see [disclosure](../METHODOLOGY.md#disclosure)). It wraps libjxl, built from its own bundled source, so the two should tie while both use the same release. Its decoder wraps jxl-rs and is not benchmarked separately. |
| **jixel**       | Rust     | Pure-Rust encoder from [awxkee/jixel](https://github.com/awxkee/jixel) (**BSD-3-Clause OR Apache-2.0**), which began as a port of libjxl-tiny. Lossy and lossless (separate `jixel-lossless` series), with its own defaults. `effort` numbers its named speeds from 1 (`UltraFast`) to 7 (`ExtraSlow`); the default is 3 (`Fast`). These are not libjxl's effort levels. No decoder. |
| **zune-jpegxl** | Rust     | Lossless only: it ignores the quality setting. A port of libjxl's fast lossless mode |

## Threads

Everything is timed on one thread, because most codecs have no other mode and one core is the fair comparison. This table is about the versions and build options used here.

| Codec | More than one thread |
| :-- | :-- |
| libjxl, gamut-jxl (encode), jxl-oxide, gamut-webp (lossless), zenpng, zune-jpegxl | Yes. In a quick test they kept 4 to 12 cores busy. |
| gamut-png, zenpng (decode), jpeg-decoder | Yes, but they gained little or nothing in that test. |
| libaom, SVT-AV1, dav1d, rav1d, libgav1 (through libavif) | Supported, not measured |
| rav1e, gamut-avif | Only for images split into tiles, which we do not do |
| libwebp, jixel | Supported, not measured |
| oxipng, zenjpeg | Supported, but left out of our build |
| libjpeg-turbo, mozjpeg, jpegli, libpng, spng, png, image-webp, image-jpeg, jpeg-encoder, zune-jpeg, zune-png, zenwebp, gamut-jpeg | We know of no such mode |

To try one, pass `--threads 0` (all cores) to its binary.

## Notes on the "zen" codecs

`zenjpeg`, `zenpng` and `zenwebp` are **AGPL-3.0**. This repository is MIT, but a benchmark binary that links one of them is covered by the AGPL if you distribute it.

- **zenjpeg's XYB mode is not measured.** jpegli's decoder rejects those files, and zenjpeg's own decoder does not convert them back to sRGB (0.8.4, July 2026). `jpegli-encode@xyb` covers XYB.
- **zenavif is not included.** Its decoder, `rav1d-safe` 0.5.7, crashed in about 10% of our decodes (June 2026).
- **zenjxl is not included.** Version 0.2.1 needed a `jxl-encoder` release that was not on crates.io (June 2026).

## Every setting

[`tunables.md`](tunables.md) lists each codec's settings, which ones we sweep, and why the others are left out. It is generated by `./bench docs`.
