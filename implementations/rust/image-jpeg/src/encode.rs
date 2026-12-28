use anyhow::Result;
use benchmark_harness::{Codec, Rgb, Threads, read_ppm};
use image::ExtendedColorType;
use image::codecs::jpeg::JpegEncoder;
use std::path::Path;

benchmark_harness::settings! {
    quality: u8, "upstream:JpegEncoder::new_with_quality", 1..=100;
}

struct Encoder {
    photo: Rgb,
    settings: Settings,
}

impl Codec for Encoder {
    type Settings = Settings;

    fn prepare(input: &Path, settings: Settings, _: Threads) -> Result<Self> {
        Ok(Self {
            photo: read_ppm(input)?,
            settings,
        })
    }

    fn run(&mut self) -> Result<Vec<u8>> {
        let mut output = Vec::new();
        let mut encoder = match self.settings.quality {
            Some(quality) => JpegEncoder::new_with_quality(&mut output, quality),
            None => JpegEncoder::new(&mut output),
        };
        let Rgb {
            width,
            height,
            pixels,
        } = &self.photo;
        encoder.encode(pixels, *width, *height, ExtendedColorType::Rgb8)?;
        Ok(output)
    }
}

fn main() -> Result<()> {
    benchmark_harness::main::<Encoder>()
}
