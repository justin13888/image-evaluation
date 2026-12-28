use anyhow::{Context, Result, bail};
use benchmark_harness::{Codec, Threads, read_file, write_ppm};
use gamut_avif::{AvifDecoder, ChromaSubsampling, DecodedFrame};
use gamut_core::{DecodeImage, ImageBuf, Rgb8};
use std::path::Path;

benchmark_harness::settings! {
    // Not a library setting: return the YCbCr planes, to check them. Never timed.
    planes: bool, "";
}

struct Decoder {
    file: Vec<u8>,
    planes: bool,
}

impl Codec for Decoder {
    type Settings = Settings;

    fn prepare(input: &Path, settings: Settings, _: Threads) -> Result<Self> {
        Ok(Self {
            file: read_file(input)?,
            planes: settings.planes == Some(true),
        })
    }

    fn run(&mut self) -> Result<Vec<u8>> {
        let decoder = AvifDecoder::new();
        if self.planes {
            return write_planes(&decoder.decode_planar(&self.file)?);
        }
        let image: ImageBuf<Rgb8> = decoder.decode_image(&self.file)?;
        let size = image.dimensions();
        write_ppm(size.width(), size.height(), image.as_samples())
    }
}

/// The format is described in harness/cpp/avif_decode.hpp.
fn write_planes(frame: &DecodedFrame) -> Result<Vec<u8>> {
    let chroma = match frame.chroma() {
        ChromaSubsampling::Cs420 => "420",
        ChromaSubsampling::Cs422 => "422",
        ChromaSubsampling::Cs444 => "444",
        ChromaSubsampling::Cs400 => "400",
        other => bail!("AV1 has no {other:?}"),
    };
    let (width, height, depth) = (frame.width(), frame.height(), frame.bit_depth());
    let mut output = format!("YCBCR {width} {height} {depth} {chroma}\n").into_bytes();
    for plane in [frame.y(), frame.cb(), frame.cr()] {
        for &sample in plane {
            if depth > 8 {
                output.extend(sample.to_le_bytes());
            } else {
                output.push(u8::try_from(sample).context("a sample exceeds its bit depth")?);
            }
        }
    }
    Ok(output)
}

fn main() -> Result<()> {
    benchmark_harness::main::<Decoder>()
}
