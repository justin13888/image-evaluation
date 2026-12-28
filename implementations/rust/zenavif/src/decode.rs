use anyhow::{Context, Result};
use benchmark_harness::{Codec, Threads, read_file, write_ppm};
use std::path::Path;
use zenavif::{
    DecodeBackend, DecodedYuv, DecoderConfig, Unstoppable, decode_av1_obu_yuv, decode_with,
};
use zenpixels::{AlphaMode, SampleLayout};
use zenpixels_convert::{ConvertPolicy, PixelConvertExt};

benchmark_harness::settings! {
    // Not a library setting: return the YCbCr planes, to check them. Never timed.
    planes: bool, "";
}

struct Decoder {
    file: Vec<u8>,
    planes: bool,
    config: DecoderConfig,
}

impl Codec for Decoder {
    type Settings = Settings;

    fn prepare(input: &Path, settings: Settings, threads: Threads) -> Result<Self> {
        Ok(Self {
            file: read_file(input)?,
            planes: settings.planes == Some(true),
            config: DecoderConfig::new()
                .threads(u32::try_from(threads.count())?)
                .prefer_8bit(true),
        })
    }

    fn run(&mut self) -> Result<Vec<u8>> {
        if self.planes {
            let container = zenavif_parse::AvifParser::from_bytes(&self.file)?;
            let stream = container.primary_data()?;
            return write_planes(&decode_av1_obu_yuv(&stream, DecodeBackend::Rav1dSafe)?);
        }
        let image = decode_with(&self.file, &self.config, &Unstoppable)?;
        let rgb = SampleLayout::RGB8;
        // Only repacks the samples. The colours stay as they are in the file.
        let image = if image.format().layout() == rgb {
            image
        } else {
            image.convert_to_layout(rgb, AlphaMode::None, &ConvertPolicy::permissive())?
        };
        let pixels = image.as_contiguous_bytes().context("rows have padding")?;
        write_ppm(image.width(), image.height(), pixels)
    }
}

/// The format is described in harness/cpp/avif_decode.hpp.
fn write_planes(frame: &DecodedYuv) -> Result<Vec<u8>> {
    let chroma = match (frame.monochrome, frame.subsampling_x, frame.subsampling_y) {
        (true, ..) => "400",
        (_, 1, 1) => "420",
        (_, 1, 0) => "422",
        _ => "444",
    };
    let (width, height, depth) = (frame.width, frame.height, frame.bit_depth);
    let mut output = format!("YCBCR {width} {height} {depth} {chroma}\n").into_bytes();
    for &sample in frame.y.iter().chain(&frame.u).chain(&frame.v) {
        if depth > 8 {
            output.extend(sample.to_le_bytes());
        } else {
            output.push(u8::try_from(sample).context("a sample exceeds its bit depth")?);
        }
    }
    Ok(output)
}

fn main() -> Result<()> {
    benchmark_harness::main::<Decoder>()
}
