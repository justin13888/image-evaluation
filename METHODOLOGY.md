# Methodology

## Photos

The default dataset, `mirrorless-raw`, is 24 public domain RAW files from 24 mirrorless cameras, 20 to 61 megapixels: full frame, APS-C and Micro Four Thirds. RAW files have never been through JPEG, so no codec gets an advantage from earlier compression. Some cameras do compress RAW files with small losses; [the manifest](datasets/mirrorless-raw.toml) records what the archive says about each.

No codec sees the RAW file itself. We develop every photo with one fixed set of settings: demosaiced by a pinned LibRaw with the camera's white balance, brightened by one factor per photo, resized to 2048 pixels in linear light (or kept at full size), and clipped to 8-bit sRGB. There is no sharpening or noise reduction, unlike in most camera JPEGs, so sizes will differ from those. The site lists every camera and step under [Photos](https://imageeval.justinchung.net/method/#photos).

The set has few portraits and no night scenes. It says nothing about screenshots, drawings or text; the `screen` dataset is there for those. Results from different datasets are never averaged together.

Today every codec gets 8-bit sRGB pixels. Display P3 and HDR are planned.

## Quality

- **Encoders** are scored against the exact pixels they were given.
- **Decoders** are scored against the reference decoder of the same file, so the encoder's loss does not count against them.
- **Lossless** files must decode to identical pixels. Each is checked. Settings that fail are shown as failed and get no size ranking.

Claims rest on **SSIMULACRA2** and **IW-SSIM**, joined by **Butteraugli** at very high quality. PSNR is recorded but supports no claim.

More than one is needed because an encoder can be tuned to score well on a metric. Several here are tuned on SSIMULACRA2 or Butteraugli. We searched the source of the main encoders and found none tuned on IW-SSIM. The [Method page](https://imageeval.justinchung.net/method/) lists what each one is tuned on, with sources. IW-SSIM has a blind spot of its own: it looks at brightness only and ignores colour.

Butteraugli counts only from very high quality up. Its authors call it [reliable for barely noticeable differences](https://github.com/google/butteraugli) and not beyond, and that is where IW-SSIM scores bunch together and tell encoders apart least.

All three are used on ordinary sRGB pictures here, which is what they were made for. Display P3 and HDR tracks will need metrics that understand those.

Metrics are not people. A few percent either way may not be visible, and only a study with human viewers can settle which file looks best.

## Comparing sizes

Each encoder is run over its whole quality range, because the same quality *number* means different things in different encoders. For each photo we compare two size-versus-quality curves over a range fixed beforehand:

| Range | SSIMULACRA2 | Must agree |
|---|---|---|
| low to medium | 30 to 50 | SSIMULACRA2, IW-SSIM |
| medium to high | 50 to 70 | SSIMULACRA2, IW-SSIM |
| high to very high | 70 to 80 | SSIMULACRA2, IW-SSIM |
| very high to excellent | 80 to 85 | SSIMULACRA2, IW-SSIM, Butteraugli |

The names are from the authors of SSIMULACRA2. The other metrics have no such scale, and their values depend heavily on the photo. Their range is therefore what the reference encoder scores at the same two points. Above 85, several encoders have no higher setting left on some photos, so the charts go on but we make no claim.

- Curves are interpolated without overshoot (PCHIP) and never extrapolated.
- A photo counts only if both encoders cover the whole range. The tables show how many did.
- The 95% interval comes from resampling the photos 10,000 times.

We call an encoder **smaller** or **larger** only when all metrics for that range agree, their intervals all exclude zero, and at least 8 photos count. Otherwise the result is "no clear difference" or "too few images".

## Settings and the time limit

- Every encoder runs with its own defaults, and at a faster and a slower speed if it has any. What its authors recommend for photos is a second series, `@recommended`, if they say it publicly. The [Tested page](https://imageeval.justinchung.net/tested/) lists every series and its source.
- Settings that only change what a metric sees, or that the authors call experimental, are not in the published study. [All settings](docs/tunables.md) can be measured with your own.
- One encode or decode may take 10 seconds, for every codec alike. For each photo we go from easy to hard settings. After one takes too long, harder ones of the same encoder are not tried and are marked as such.
- We measure several codecs at once, which slows each of them down. So one that goes over the limit is run again with the machine to itself, and only that counts.
- An encoder is compared only over the quality ranges it finished. Elsewhere it says "over the time limit".

## Speed and memory

- Codecs run one at a time, on one thread, pinned to a single fast core. Some could use more: [which ones](docs/codecs.md).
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

For AVIF, that rule covers the decoded YCbCr pixels, not the conversion to RGB that follows, which the AV1 standard leaves open. So every AVIF decoder is judged on its YCbCr pixels, which must equal libavif's exactly. The largest difference in RGB is reported next to that and is not counted as an error. A decoder that does its own conversion can differ by one level in a few RGB samples while its YCbCr is exact.

## What is left out

- HEIF, because of its licensing and because we know of no competitive open implementations.
- Hardware codecs.

## Disclosure

The author of this benchmark also writes [gamut](https://github.com/visualcommons/gamut), one of the codecs tested. It follows the same rules as the others.

## Think a result is wrong?

Please [open an issue](https://github.com/justin13888/image-evaluation/issues). The most useful reports name the codec, the setting you would use instead, and a source for it.
