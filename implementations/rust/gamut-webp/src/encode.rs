use anyhow::{Context, Result};
use benchmark_harness::{Codec, Rgb, Threads, read_ppm};
use gamut_core::{Dimensions, EncodeImage, ImageRef, Rgb8};
use gamut_webp::{
    ChromaDownsampling, Effort, LossyPreset, Psnr, WebpConfig, WebpEncoder, WebpMode,
};
use std::path::Path;

benchmark_harness::settings! {
    // Sets the filter and noise shaping settings below. Those that are given too win.
    preset: LossyPreset, "upstream:WebpConfig::with_lossy_preset", {
        "default" => LossyPreset::Default,
        "picture" => LossyPreset::Picture,
        "photo" => LossyPreset::Photo,
        "drawing" => LossyPreset::Drawing,
        "icon" => LossyPreset::Icon,
        "text" => LossyPreset::Text,
    };
    quality: u8, "upstream:WebpConfig::quality", 0..=100;
    method: u8, "upstream:WebpConfig::effort", 0..=6;
    segments: u8, "upstream:WebpConfig::segments", 1..=4;
    sns_strength: u8, "upstream:WebpConfig::sns_strength", 0..=100;
    filter_strength: u8, "upstream:WebpConfig::filter_strength", 0..=100;
    filter_sharpness: u8, "upstream:WebpConfig::filter_sharpness", 0..=7;
    autofilter: bool, "upstream:WebpConfig::autofilter";
    sharp_yuv: ChromaDownsampling, "upstream:WebpConfig::chroma_downsampling",
        {"false" => ChromaDownsampling::Box, "true" => ChromaDownsampling::Sharp};
    target_size: u32, "upstream:WebpConfig::target_size", 1..=1_073_741_824;
    target_psnr: f32, "upstream:WebpConfig::target_psnr", 1.0..=99.0;
    passes: u8, "upstream:WebpConfig::passes", 1..=255;
}

struct Encoder {
    photo: Rgb,
    encoder: WebpEncoder,
}

impl Codec for Encoder {
    type Settings = Settings;

    fn prepare(input: &Path, settings: Settings, threads: Threads) -> Result<Self> {
        let mut config = WebpConfig::default();
        config.mode = WebpMode::Lossy;
        config.threads = threads.non_zero();
        if let Some(preset) = settings.preset {
            config = config.with_lossy_preset(preset);
        }
        if let Some(level) = settings.method {
            config.effort = Effort::from_level(level).context("no such method")?;
        }
        if let Some(psnr) = settings.target_psnr {
            config.target_psnr = Psnr::from_db(psnr.into());
        }
        benchmark_harness::assign!(config, settings:
            quality,
            segments,
            sns_strength,
            filter_strength,
            filter_sharpness,
            autofilter,
            sharp_yuv => chroma_downsampling,
            target_size,
            passes,
        );
        Ok(Self {
            photo: read_ppm(input)?,
            encoder: WebpEncoder::from_config(config),
        })
    }

    fn run(&mut self) -> Result<Vec<u8>> {
        let size = Dimensions::new(self.photo.width, self.photo.height)?;
        let image = ImageRef::<Rgb8>::new(&self.photo.pixels, size)?;
        Ok(self.encoder.encode_to_vec(image)?)
    }
}

fn main() -> Result<()> {
    benchmark_harness::main::<Encoder>()
}
