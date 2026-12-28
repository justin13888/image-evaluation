use anyhow::Result;
use benchmark_harness::{Codec, Rgb, Threads, read_ppm};
use image_webp::{ColorType, EncoderParams, WebPEncoder};
use std::path::Path;

benchmark_harness::settings! {
    // Lossless unless quality is given.
    quality: u8, "upstream:EncoderParams::lossy_quality EncoderParams::use_lossy", 0..=100;
    predictor_transform: bool, "upstream:EncoderParams::use_predictor_transform";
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
        let settings = &self.settings;
        let mut params = EncoderParams::default();
        params.use_lossy = settings.quality.is_some();
        benchmark_harness::assign!(params, settings:
            quality => lossy_quality,
            predictor_transform => use_predictor_transform,
        );
        let mut output = Vec::new();
        let mut encoder = WebPEncoder::new(&mut output);
        encoder.set_params(params);
        let Rgb {
            width,
            height,
            pixels,
        } = &self.photo;
        encoder.encode(pixels, *width, *height, ColorType::Rgb8)?;
        Ok(output)
    }
}

fn main() -> Result<()> {
    benchmark_harness::main::<Encoder>()
}
