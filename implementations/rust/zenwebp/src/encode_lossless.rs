use anyhow::Result;
use benchmark_harness::{Codec, Rgb, Threads, read_ppm};
use std::path::Path;
use zenwebp::{EncodeRequest, LosslessConfig, PixelLayout};

benchmark_harness::settings! {
    // How long to search, not how close to the photo.
    quality: f32, "upstream:LosslessConfig::with_quality", 0.0..=100.0;
    method: u8, "upstream:LosslessConfig::with_method", 0..=6;
    // Changes pixels unless it is 100: 99 a little, 0 the most.
    near_lossless: u8, "upstream:LosslessConfig::with_near_lossless", 0..=100;
}

struct Encoder {
    photo: Rgb,
    config: LosslessConfig,
}

impl Codec for Encoder {
    type Settings = Settings;

    fn prepare(input: &Path, settings: Settings, _: Threads) -> Result<Self> {
        let config = LosslessConfig::new();
        benchmark_harness::apply!(config, settings:
            quality => with_quality,
            method => with_method,
            near_lossless => with_near_lossless,
        );
        Ok(Self {
            photo: read_ppm(input)?,
            config,
        })
    }

    fn run(&mut self) -> Result<Vec<u8>> {
        let Rgb {
            width,
            height,
            pixels,
        } = &self.photo;
        let request =
            EncodeRequest::lossless(&self.config, pixels, PixelLayout::Rgb8, *width, *height);
        Ok(request.encode()?)
    }
}

fn main() -> Result<()> {
    benchmark_harness::main::<Encoder>()
}
