use anyhow::{Context, Result};
use benchmark_harness::{Codec, Rgb, Threads, read_ppm};
use gamut_core::{Dimensions, EncodeImage, ImageRef, Rgb8};
use gamut_webp::{Effort, LosslessPreset, NearLossless, WebpConfig, WebpEncoder};
use std::path::Path;

benchmark_harness::settings! {
    // Sets quality and method, like `cwebp -z`. Those that are given too win.
    preset: u8, "upstream:WebpConfig::with_lossless_preset", 0..=9;
    // How long to search, not how close to the photo.
    quality: u8, "upstream:WebpConfig::quality", 0..=100;
    method: u8, "upstream:WebpConfig::effort", 0..=6;
    // Changes pixels: 99 a little, 0 the most.
    near_lossless: u8, "upstream:WebpConfig::near_lossless", 0..=99;
}

struct Encoder {
    photo: Rgb,
    encoder: WebpEncoder,
}

impl Codec for Encoder {
    type Settings = Settings;

    fn prepare(input: &Path, settings: Settings, threads: Threads) -> Result<Self> {
        let mut config = WebpConfig::default(); // lossless
        config.threads = threads.non_zero();
        if let Some(level) = settings.preset {
            let preset = LosslessPreset::from_level(level).context("no such preset")?;
            config = config.with_lossless_preset(preset);
        }
        if let Some(level) = settings.method {
            config.effort = Effort::from_level(level).context("no such method")?;
        }
        if let Some(strength) = settings.near_lossless {
            config.near_lossless = Some(NearLossless::new(strength)?);
        }
        benchmark_harness::assign!(config, settings: quality);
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
