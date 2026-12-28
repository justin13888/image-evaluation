use anyhow::Result;
use benchmark_harness::{Codec, Rgb, Threads, read_ppm};
use std::path::Path;
use zenwebp::{EncodeRequest, LossyConfig, PixelLayout, Preset};

benchmark_harness::settings! {
    // Sets the filter and noise shaping settings below. Those that are given too win.
    preset: Preset, "upstream:LossyConfig::with_preset_value", {
        "default" => Preset::Default,
        "picture" => Preset::Picture,
        "photo" => Preset::Photo,
        "drawing" => Preset::Drawing,
        "icon" => Preset::Icon,
        "text" => Preset::Text,
        "auto" => Preset::Auto,
    };
    quality: f32, "upstream:LossyConfig::with_quality", 0.0..=100.0;
    method: u8, "upstream:LossyConfig::with_method", 0..=6;
    segments: u8, "upstream:LossyConfig::with_segments", 1..=4;
    sns_strength: u8, "upstream:LossyConfig::with_sns_strength", 0..=100;
    filter_strength: u8, "upstream:LossyConfig::with_filter_strength", 0..=100;
    filter_sharpness: u8, "upstream:LossyConfig::with_filter_sharpness", 0..=7;
    target_size: u32, "upstream:LossyConfig::with_target_size", 1..=1_073_741_824;
    target_psnr: f32, "upstream:LossyConfig::with_target_psnr", 1.0..=99.0;
    target_zensim: f32, "upstream:LossyConfig::with_target_zensim", 0.0..=100.0;
}

struct Encoder {
    photo: Rgb,
    config: LossyConfig,
}

impl Codec for Encoder {
    type Settings = Settings;

    fn prepare(input: &Path, settings: Settings, _: Threads) -> Result<Self> {
        let config = LossyConfig::new();
        benchmark_harness::apply!(config, settings:
            preset => with_preset_value,
            quality => with_quality,
            method => with_method,
            segments => with_segments,
            sns_strength => with_sns_strength,
            filter_strength => with_filter_strength,
            filter_sharpness => with_filter_sharpness,
            target_size => with_target_size,
            target_psnr => with_target_psnr,
            target_zensim => with_target_zensim,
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
            EncodeRequest::lossy(&self.config, pixels, PixelLayout::Rgb8, *width, *height);
        Ok(request.encode()?)
    }
}

fn main() -> Result<()> {
    benchmark_harness::main::<Encoder>()
}
