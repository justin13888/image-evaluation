use anyhow::{Result, ensure};
use benchmark_harness::{Codec, Rgb, Threads, read_ppm};
use image::codecs::png::{CompressionType, FilterType, PngEncoder};
use image::{ExtendedColorType, ImageEncoder};
use std::path::Path;

benchmark_harness::settings! {
    compression: CompressionType, "upstream:CompressionType", {
        "uncompressed" => CompressionType::Uncompressed,
        "fast" => CompressionType::Fast,
        "default" => CompressionType::Default,
        "best" => CompressionType::Best,
    };
    // A number instead of a word.
    level: u8, "upstream:CompressionType", 1..=9;
    filter: FilterType, "upstream:FilterType", {
        "none" => FilterType::NoFilter,
        "sub" => FilterType::Sub,
        "up" => FilterType::Up,
        "average" => FilterType::Avg,
        "paeth" => FilterType::Paeth,
        "adaptive" => FilterType::Adaptive,
    };
}

struct Encoder {
    photo: Rgb,
    compression: CompressionType,
    filter: FilterType,
}

impl Codec for Encoder {
    type Settings = Settings;

    fn prepare(input: &Path, settings: Settings, _: Threads) -> Result<Self> {
        ensure!(
            settings.compression.is_none() || settings.level.is_none(),
            "give either compression or level"
        );
        let level = settings.level.map(CompressionType::Level);
        Ok(Self {
            photo: read_ppm(input)?,
            compression: settings.compression.or(level).unwrap_or_default(),
            filter: settings.filter.unwrap_or_default(),
        })
    }

    fn run(&mut self) -> Result<Vec<u8>> {
        let mut output = Vec::new();
        let encoder = PngEncoder::new_with_quality(&mut output, self.compression, self.filter);
        let Rgb {
            width,
            height,
            pixels,
        } = &self.photo;
        encoder.write_image(pixels, *width, *height, ExtendedColorType::Rgb8)?;
        Ok(output)
    }
}

fn main() -> Result<()> {
    benchmark_harness::main::<Encoder>()
}
