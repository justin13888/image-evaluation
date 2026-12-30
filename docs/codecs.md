# Codecs

<!-- Written by ./bench docs from implementations/*/*/. Do not edit. -->

Every codec runs on one thread and is built from source with the same compiler options. *Threads* says whether it could use more.

## JPEG

| About | Programs | Built from | Language | Threads |
| --- | --- | --- | --- | --- |
| JPEG in pure Rust, with quantization like jpegli's or mozjpeg's. | `gamut-jpeg-encode`<br>`gamut-jpeg-lossless-encode`<br>`gamut-jpeg-decode` | gamut-jpeg 1.0.0 at eb3899188b (MIT OR Apache-2.0) | rust | No |
| The JPEG encoder of the image crate. | `image-jpeg-encode` | image 0.25.10 (MIT OR Apache-2.0) | rust | No |
| JPEG decoder in pure Rust. | `jpeg-decoder-decode` | jpeg-decoder 0.3.2 (MIT OR Apache-2.0) | rust | Yes, with little or no gain in a quick test |
| JPEG encoder in pure Rust. | `jpeg-encoder-encode` | jpeg-encoder 0.7.1 ((MIT OR Apache-2.0) AND IJG) | rust | No |
| Google's JPEG encoder, tuned by perceptual metrics. It has no releases, so it is pinned to a commit. Its decoder only scores XYB files, which other decoders show in wrong colours. | `jpegli-decode`<br>`jpegli-encode` | jpegli at c7d342c25d (BSD-3-Clause) | c++ | No |
| The JPEG library most software uses. | `libjpeg-turbo-decode` (reference)<br>`libjpeg-turbo-encode` (reference) | libjpeg-turbo 3.2.2 at 1c00544ba9 (IJG AND BSD-3-Clause) | c | No |
| Mozilla's JPEG encoder. It trades speed for smaller files on purpose. | `mozjpeg-decode`<br>`mozjpeg-encode` | mozjpeg 4.1.5 at 6c9f0897af (IJG AND BSD-3-Clause) | c | No |
| JPEG in pure Rust, with quantization like jpegli's or mozjpeg's. | `zenjpeg-encode`<br>`zenjpeg-decode` | zenjpeg 0.9.1 (AGPL-3.0-only OR LicenseRef-Imazen-Commercial) | rust | Left out of our build |
| JPEG decoder in pure Rust, used by the image crate. | `zune-jpeg-decode` | zune-core 0.5.6 (MIT OR Apache-2.0 OR Zlib)<br>zune-jpeg 0.5.19 (MIT OR Apache-2.0 OR Zlib) | rust | No |

## PNG

| About | Programs | Built from | Language | Threads |
| --- | --- | --- | --- | --- |
| PNG in pure Rust. | `gamut-png-encode`<br>`gamut-png-decode` | gamut-png 1.0.0 at eb3899188b (MIT OR Apache-2.0) | rust | Yes, with little or no gain in a quick test |
| The png crate, as the image crate uses it. | `image-png-decode`<br>`image-png-encode` | image 0.25.10 (MIT OR Apache-2.0)<br>png 0.18.1 (MIT OR Apache-2.0) | rust | No |
| The reference for PNG. | `libpng-decode` (reference)<br>`libpng-encode` (reference) | libpng 1.6.59 at cd952f49f9 (libpng-2.0) | c | No |
| PNG optimizer. Here it writes the file straight from the pixels. | `oxipng-encode` | oxipng 10.2.1 (MIT) | rust | Left out of our build |
| A PNG library made for speed. | `spng-decode`<br>`spng-encode` | spng 0.7.4 at fb768002d4 (BSD-2-Clause) | c | No |
| PNG in pure Rust. | `zenpng-encode`<br>`zenpng-decode` | zenpng 0.2.1 (AGPL-3.0-only OR LicenseRef-Imazen-Commercial) | rust | Yes. In a quick test it kept 4 to 12 cores busy. |
| PNG in pure Rust. | `zune-png-decode`<br>`zune-png-encode` | zune-core 0.5.6 (MIT OR Apache-2.0 OR Zlib)<br>zune-png 0.5.4 (MIT OR Apache-2.0 OR Zlib) | rust | No |

## WebP

| About | Programs | Built from | Language | Threads |
| --- | --- | --- | --- | --- |
| WebP in pure Rust. | `gamut-webp-encode`<br>`gamut-webp-lossless-encode`<br>`gamut-webp-decode` | gamut-webp 1.0.0 at eb3899188b (MIT OR Apache-2.0) | rust | The lossless encoder: yes. In a quick test it kept 4 to 12 cores busy. |
| The WebP codec of the image crate. | `image-webp-decode`<br>`image-webp-encode` | image 0.25.10 (MIT OR Apache-2.0)<br>image-webp 0.2.5 (MIT OR Apache-2.0) | rust | No |
| The reference for WebP. | `libwebp-decode` (reference)<br>`libwebp-encode` (reference) | libwebp 1.6.0 at 4fa2191233 (BSD-3-Clause) | c | Yes, not measured |
| WebP in pure Rust. | `zenwebp-encode`<br>`zenwebp-lossless-encode`<br>`zenwebp-decode` | zenwebp 0.5.2 ((AGPL-3.0-only OR LicenseRef-Imazen-Commercial) AND (MIT OR Apache-2.0)) | rust | No |

## AVIF

| About | Programs | Built from | Language | Threads |
| --- | --- | --- | --- | --- |
| VideoLAN's AV1 decoder, called through libavif. | `dav1d-decode` | dav1d 1.5.5-137-gfea53428 at fea5342874 (BSD-2-Clause)<br>libavif 1.4.2 at c5240fc79f (BSD-2-Clause) | c | Yes, not measured |
| AVIF in pure Rust. Its API is not frozen yet. Its conversion to RGB is its own and can differ by one level. | `gamut-avif-encode`<br>`gamut-avif-decode` | gamut-avif 3.0.0 at eb3899188b (MIT OR Apache-2.0) | rust | Only for images split into tiles, which is off unless asked |
| The reference for AVIF. Encodes with libaom and decodes with dav1d. | `libavif-decode` (reference)<br>`libavif-encode` (reference) | aom 3.15.3 at b141d9c45d (BSD-2-Clause)<br>libavif 1.4.2 at c5240fc79f (BSD-2-Clause) | c | Yes, not measured |
| Google's AV1 decoder, called through libavif. | `libgav1-decode` | libavif 1.4.2 at c5240fc79f (BSD-2-Clause)<br>libgav1 0.20.0 at c05bf9be66 (Apache-2.0) | c++ | Yes, not measured |
| A Rust port of dav1d, called through libavif. | `rav1d-decode` | libavif 1.4.2 at c5240fc79f (BSD-2-Clause)<br>rav1d 1.1.0 at 782dab2135 (BSD-2-Clause) | rust | Yes, not measured |
| AV1 encoder in Rust. | `rav1e-encode` | rav1e 0.8.1 (BSD-2-Clause) | rust | Only for images split into tiles, which is off unless asked |
| Intel and Netflix's AV1 encoder, called through libavif. | `svt-av1-encode` | SVT-AV1 4.3.0 at e3d63405f9 (BSD-3-Clause-Clear)<br>libavif 1.4.2 at c5240fc79f (BSD-2-Clause) | c | Yes, not measured |
| AVIF in pure Rust. It encodes with a port of SVT-AV1 or a fork of rav1e, and decodes with a fork of rav1d. | `zenavif-encode`<br>`zenavif-decode` | zenavif 0.2.0 (AGPL-3.0-only OR LicenseRef-Imazen-Commercial) | rust | Yes, not measured |

## JPEG XL

| About | Programs | Built from | Language | Threads |
| --- | --- | --- | --- | --- |
| Encodes with its own copy of libjxl, so the two should tie. Also has a small lossless encoder in pure Rust. Decodes with jxl-rs. | `gamut-jxl-encode`<br>`gamut-jxl-pure-encode`<br>`gamut-jxl-decode` | gamut-jxl 1.0.0 at eb3899188b (MIT OR Apache-2.0) | rust | The libjxl encoder: yes. In a quick test it kept 4 to 12 cores busy. |
| Experimental JPEG XL encoder in pure Rust, for photos from cameras. Not released. Only for distances from 0.5 to 2, and with one speed. | `gamut-meridian-encode` | gamut-meridian 0.1.0 at eb3899188b (MIT OR Apache-2.0) | rust | No |
| JPEG XL encoder in pure Rust that began as a port of libjxl-tiny. Its effort counts its named speeds from 1 (UltraFast) to 7 (ExtraSlow), which are not libjxl's. | `jixel-encode` | jixel 0.6.0 (BSD-3-Clause OR Apache-2.0) | rust | Yes, not measured |
| JPEG XL decoder in pure Rust. | `jxl-oxide-decode` | jxl-oxide 0.12.6 (MIT OR Apache-2.0) | rust | Yes. In a quick test it kept 4 to 12 cores busy. |
| The libjxl authors' decoder in Rust. | `jxl-rs-decode` | jxl 0.8.0 (BSD-3-Clause) | rust | No |
| The reference for JPEG XL. | `libjxl-decode` (reference)<br>`libjxl-encode` (reference) | libjxl 0.13.0 at 5a7da83447 (BSD-3-Clause) | c++ | Yes. In a quick test it kept 4 to 12 cores busy. |
| JPEG XL in pure Rust. The decoder is a fork of jxl-rs. | `zenjxl-encode`<br>`zenjxl-lossless-encode`<br>`zenjxl-decode` | jxl-encoder 0.4.1 (AGPL-3.0-only OR LicenseRef-Imazen-Commercial)<br>zenjxl 0.3.0 (AGPL-3.0-only OR LicenseRef-Imazen-Commercial) | rust | Yes, not measured |
| A port of libjxl's fast lossless encoder. | `zune-jpegxl-encode` | zune-core 0.5.6 (MIT OR Apache-2.0 OR Zlib)<br>zune-jpegxl 0.5.5 (MIT OR Apache-2.0 OR Zlib) | rust | Yes. In a quick test it kept 4 to 12 cores busy. |

## What encoders are tuned for

An encoder does well on the metric it was tuned with. This is what the authors say.

| Codec | With | Tuned for | Source |
| --- | --- | --- | --- |
| jpegli | always | Butteraugli and SSIMULACRA2 | <https://arxiv.org/abs/2403.18589> |
| mozjpeg | always | PSNR-HVS | `mozjpeg/cjpeg.c` |
| zenjpeg | always | Butteraugli and SSIMULACRA2 | `zenjpeg/src/encode/encoder_types.rs` |
| zenwebp | always | Butteraugli and SSIMULACRA2 | `zenwebp/src/encoder/api.rs` |
| gamut-avif | always | SSIMULACRA2 and PSNR | `gamut-avif/STATUS.md` |
| libavif | tune=iq | SSIMULACRA2, then checked by eye | `aom/CHANGELOG` |
| libavif | tune=ssimulacra2 | SSIMULACRA2 | `aom/CHANGELOG` |
| libavif | tune=ssim | SSIM | `aom/aom/aomcx.h` |
| libavif | tune=psnr | PSNR | `aom/aom/aomcx.h` |
| rav1e | tune=psychovisual | Its own psychovisual measure | `rav1e/src/bin/common.rs` |
| rav1e | tune=psnr | PSNR | `rav1e/src/bin/common.rs` |
| svt-av1 | tune=iq | Still images, metric not stated | `SVT-AV1/Docs/Parameters.md` |
| svt-av1 | tune=psnr | PSNR | `SVT-AV1/Docs/Parameters.md` |
| gamut-jxl | always | Butteraugli, as it runs libjxl | <https://github.com/libjxl/libjxl/blob/main/doc/encode_effort.md> |
| gamut-meridian | always | SSIMULACRA2, Butteraugli and ColorVideoVDP | `gamut-meridian/DESIGN.md` |
| jixel | always | SSIMULACRA2 | `jixel/src/encode_image.rs` |
| libjxl | always | Butteraugli | `libjxl/doc/encode_effort.md` |

## What authors recommend for photos

Each is measured as its own series. Encoders that are not listed recommend nothing beyond their defaults.

| Encoder | Settings | They say | Source |
| --- | --- | --- | --- |
| jpegli-encode | subsampling=444 | What its own tool, cjpegli, does unless told otherwise. | `jpegli/tools/cjpegli.cc` |
| zenjpeg-encode | optimization=hybrid-progressive | What its middle effort, “balanced”, stands for. | `zenjpeg/src/encode/encoder_types.rs` |
| gamut-webp-encode | preset=photo | The preset for “an outdoor photograph with natural lighting”. | `gamut-webp/src/config/lossy_preset.rs` |
| libwebp-encode | preset=photo | The preset for an “outdoor photograph, with natural lighting”. | `libwebp/src/webp/encode.h` |
| libwebp-encode | method=4, quality=75.0 | Level 6 of 9, “a good default level”. | `libwebp/src/webp/encode.h` |
| zenwebp-encode | preset=photo | “Best for landscapes, nature, and outdoor scenes.” | `zenwebp/src/encoder/api.rs` |
| rav1e-encode | still_picture=True | Its “still picture mode”. | `rav1e/src/bin/common.rs` |
| svt-av1-encode | tune=iq | The only tune described as “still image only”. | `SVT-AV1/Docs/Parameters.md` |
| zenjxl-encode | mode=experimental | “For production encoding where quality per byte is the goal.” | `jxl-encoder/src/api/strategy.rs` |
