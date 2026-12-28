# Methodology

## Photos

The default dataset, `mirrorless-raw`, is 24 public domain RAW files from 24 mirrorless cameras, 20 to 61 megapixels: full frame, APS-C and Micro Four Thirds. RAW files have never been through JPEG, so no codec gets an advantage from earlier compression. They are developed by a pinned version of LibRaw with one fixed set of settings, at full size and at 2048 pixels.

The set has few portraits and no night scenes. It says nothing about screenshots, drawings or text; the `screen` dataset is there for those. Results from different datasets are never averaged together.

Today every codec gets 8-bit sRGB pixels. Display P3 and HDR are planned.

## Quality

- **Encoders** are scored against the exact pixels they were given.
- **Decoders** are scored against the reference decoder of the same file, so the encoder's loss does not count against them.
- **Lossless** files must decode to identical bytes.

Claims rest on two metrics, **SSIMULACRA2** and **IW-SSIM**. Butteraugli and PSNR are recorded but support no claim.

Two are needed because an encoder can be tuned to score well on a metric. Several here are tuned on SSIMULACRA2 or Butteraugli. We searched the source of the main encoders and found none tuned on IW-SSIM. The [Method page](https://imageeval.justinchung.net/method/) lists what each one is tuned on, with sources. IW-SSIM has a blind spot of its own: it looks at brightness only and ignores colour.

Metrics are not people. A few percent either way may not be visible, and only a study with human viewers can settle which file looks best.

## Comparing sizes

Each encoder is run over its whole quality range, because the same quality *number* means different things in different encoders. For each photo we compare two size-versus-quality curves over a range fixed beforehand:

| Range | SSIMULACRA2 |
|---|---|
| medium to high | 50 to 70 |
| high to very high | 70 to 80 |

The names are from the authors of SSIMULACRA2. IW-SSIM has no such scale, and its values depend heavily on the photo. Its range is therefore what the reference encoder scores at the same two points.

- Curves are interpolated without overshoot (PCHIP) and never extrapolated.
- A photo counts only if both encoders cover the whole range. The tables show how many did.
- The 95% interval comes from resampling the photos 10,000 times.

We call an encoder **smaller** or **larger** only when both metrics agree, both intervals exclude zero, and at least 8 photos count. Otherwise the result is "no clear difference" or "too few images".

## Speed and memory

- Codecs run one at a time. One-thread runs are pinned to a single fast core; all-core runs may use everything.
- Output is discarded, so disks do not matter. Starting the process and reading the input are included, spread over many passes. A codec that does nothing is timed as well, to show how small that part is.
- Fast codecs are repeated more than slow ones, because start-up noise only matters for the fast ones.
- Every lossy encoder with a speed setting is measured at three of them. Compare those at equal quality, not by name: "speed 6" means something different in each encoder.
- Everything is compiled for the exact CPU it runs on and uses the same memory allocator (mimalloc). Speeds from two machines cannot be compared.
- Peak memory includes the process itself and the input image.

`./bench check` looks for signs that a run measured the harness instead of the codecs. It only reports; it never changes or drops a result.

## What a clean run does not prove

The codecs agreed on opaque 8-bit photos, apart from the small decoder differences described below the list. These are not tested:

- colour profiles, EXIF, and other metadata
- transparency, animation, grayscale and palettes
- more than 8 bits per channel
- decoding anything except 4:2:0 lossy files
- a bug shared by a format's reference encoder and decoder

JPEG and lossy JPEG XL allow decoders to differ slightly, so a decoder with a very high but finite PSNR is not broken. WebP and AVIF do not allow it.

For AVIF, that rule covers the decoded YCbCr pixels, not the conversion to RGB that follows, which the AV1 standard leaves open. So every AVIF decoder is judged on its YCbCr pixels, which must equal libavif's exactly. The largest difference in RGB is reported next to that and is not counted as an error. `gamut-avif-decode` does its own conversion: in our check of 123 files, its YCbCr always matched libavif's, but in 53 files a few RGB samples differed by one level.

## Disclosure

The author of this benchmark also writes [gamut](https://github.com/visualcommons/gamut), one of the codecs tested. It follows the same rules as the others.

## Think a result is wrong?

Please [open an issue](https://github.com/justin13888/image-evaluation/issues). The most useful reports name the codec, the setting you would use instead, and a source for it.
