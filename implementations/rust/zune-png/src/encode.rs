use anyhow::{Result, anyhow};
use benchmark_harness::{Codec, Rgb, Threads, read_ppm};
use std::path::Path;
use zune_core::bit_depth::BitDepth;
use zune_core::colorspace::ColorSpace;
use zune_core::options::{EncoderOptions, PngCompression};
use zune_png::PngEncoder;

benchmark_harness::settings! {
    compression: PngCompression, "upstream:EncoderOptions::set_png_compression_level", {
        "none" => PngCompression::NoCompression,
        "fastest" => PngCompression::Fastest,
        "fast" => PngCompression::Fast,
        "balanced" => PngCompression::Balanced,
        "high" => PngCompression::High,
    };
}

struct Encoder {
    photo: Rgb,
    options: EncoderOptions,
}

impl Codec for Encoder {
    type Settings = Settings;

    fn prepare(input: &Path, settings: Settings, _: Threads) -> Result<Self> {
        let photo = read_ppm(input)?;
        let (width, height) = (photo.width as usize, photo.height as usize);
        let options = EncoderOptions::new(width, height, ColorSpace::RGB, BitDepth::Eight);
        benchmark_harness::apply!(options, settings: compression => set_png_compression_level);
        Ok(Self { photo, options })
    }

    fn run(&mut self) -> Result<Vec<u8>> {
        let mut output = Vec::new();
        PngEncoder::new(&self.photo.pixels, self.options)
            .encode(&mut output)
            .map_err(|error| anyhow!("{error:?}"))?;
        Ok(output)
    }
}

fn main() -> Result<()> {
    benchmark_harness::main::<Encoder>()
}
