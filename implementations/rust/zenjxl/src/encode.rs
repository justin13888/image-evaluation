use anyhow::{Result, bail};
use benchmark_harness::{Codec, Rgb, Threads, read_ppm};
use jxl_encoder::api::EncoderStrategy;
use jxl_encoder::{EncoderMode, LossyTuning};
use std::path::Path;
use zenjxl::{LossyConfig, PixelLayout, ProgressiveMode};

benchmark_harness::settings! {
    distance: f32, "upstream:LossyConfig::new", 0.01..=25.0;
    effort: u8, "upstream:LossyConfig::with_effort", 1..=13;
    mode: EncoderMode, "upstream:LossyConfig::with_mode",
        {"reference" => EncoderMode::Reference, "experimental" => EncoderMode::Experimental};
    strategy: EncoderStrategy, "upstream:LossyConfig::with_strategy", {
        "libjxl" => EncoderStrategy::Libjxl,
        "lean-faster" => EncoderStrategy::LeanFaster,
        "zenjxl" => EncoderStrategy::Zenjxl,
        "aggressive" => EncoderStrategy::Aggressive,
    };
    tuning: LossyTuning, "upstream:LossyConfig::with_lossy_tuning", {
        "standard" => LossyTuning::Standard,
        "balanced" => LossyTuning::Balanced,
        "butteraugli" => LossyTuning::Butteraugli,
        "ssim2" => LossyTuning::Ssim2,
        "zensim" => LossyTuning::Zensim,
        "cvvdp" => LossyTuning::Cvvdp,
    };
    epf_level: i8, "upstream:LossyConfig::with_epf_level", (-1)..=3;
    noise: bool, "upstream:LossyConfig::with_noise";
    photon_noise_iso: f32, "upstream:LossyConfig::with_photon_noise_iso", 0.0..=100_000.0;
    denoise: bool, "upstream:LossyConfig::with_denoise";
    dot_detection: bool, "upstream:LossyConfig::with_dot_detection";
    resampling: u32, "upstream:LossyConfig::with_resampling",
        {"1" => 1, "2" => 2, "4" => 4, "8" => 8};
    auto_resampling: bool, "upstream:LossyConfig::with_auto_resampling";
    faster_decoding: u8, "upstream:LossyConfig::with_faster_decoding", 0..=4;
    progressive: ProgressiveMode, "upstream:LossyConfig::with_progressive", {
        "single" => ProgressiveMode::Single,
        "spectral" => ProgressiveMode::Spectral,
        "quantized-ac" => ProgressiveMode::QuantizedAcFullAc,
    };
    progressive_dc: u8, "upstream:LossyConfig::with_progressive_dc", 0..=2;
    center_first: bool, "upstream:LossyConfig::with_center_first";
}

struct Encoder {
    photo: Rgb,
    config: LossyConfig,
}

impl Codec for Encoder {
    type Settings = Settings;

    fn prepare(input: &Path, settings: Settings, threads: Threads) -> Result<Self> {
        let Some(distance) = settings.distance else {
            bail!("zenjxl has no default distance");
        };
        let photon_noise_iso = settings.photon_noise_iso.map(Some);
        let config = LossyConfig::new(distance).with_threads(threads.count());
        benchmark_harness::apply!(config, settings:
            effort => with_effort,
            mode => with_mode,
            strategy => with_strategy,
            tuning => with_lossy_tuning,
            epf_level => with_epf_level,
            noise => with_noise,
            denoise => with_denoise,
            dot_detection => with_dot_detection,
            resampling => with_resampling,
            auto_resampling => with_auto_resampling,
            faster_decoding => with_faster_decoding,
            progressive => with_progressive,
            progressive_dc => with_progressive_dc,
            center_first => with_center_first,
        );
        let config = match photon_noise_iso {
            Some(iso) => config.with_photon_noise_iso(iso),
            None => config,
        };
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
        Ok(self
            .config
            .encode(pixels, *width, *height, PixelLayout::Rgb8)?)
    }
}

fn main() -> Result<()> {
    benchmark_harness::main::<Encoder>()
}
