use anyhow::Result;
use benchmark_harness::{Codec, Rgb, Threads, read_ppm};
use jxl_encoder::EncoderMode;
use jxl_encoder::api::{EncoderStrategy, SectionedTrees};
use std::path::Path;
use zenjxl::{LosslessConfig, PixelLayout};

benchmark_harness::settings! {
    effort: u8, "upstream:LosslessConfig::with_effort", 1..=13;
    mode: EncoderMode, "upstream:LosslessConfig::with_mode",
        {"reference" => EncoderMode::Reference, "experimental" => EncoderMode::Experimental};
    strategy: EncoderStrategy, "upstream:LosslessConfig::with_strategy", {
        "libjxl" => EncoderStrategy::Libjxl,
        "lean-faster" => EncoderStrategy::LeanFaster,
        "zenjxl" => EncoderStrategy::Zenjxl,
        "aggressive" => EncoderStrategy::Aggressive,
    };
    sectioned_trees: SectionedTrees, "upstream:LosslessConfig::with_sectioned_trees", {
        "auto" => SectionedTrees::Auto,
        "off" => SectionedTrees::Off,
        "on" => SectionedTrees::On,
        "hybrid" => SectionedTrees::Hybrid,
    };
    faster_decoding: u8, "upstream:LosslessConfig::with_faster_decoding", 0..=4;
    fast_decode: bool, "upstream:LosslessConfig::with_fast_decode";
    // Groups of 128, 256, 512 or 1024 pixels.
    group_size: u8, "upstream:LosslessConfig::with_modular_group_size", 0..=3;
    squeeze: bool, "upstream:LosslessConfig::with_squeeze";
    tree_sample_fraction: f32, "upstream:LosslessConfig::with_tree_learning_sample_fraction",
        0.0..=1.0;
    predictor: u8, "upstream:LosslessConfig::with_modular_predictor", 0..=15;
    palette_colors: u32, "upstream:LosslessConfig::with_modular_palette_colors", 0..=70_913;
    // Changes pixels.
    lossy_palette: bool, "upstream:LosslessConfig::with_lossy_palette";
}

struct Encoder {
    photo: Rgb,
    config: LosslessConfig,
}

impl Codec for Encoder {
    type Settings = Settings;

    fn prepare(input: &Path, settings: Settings, threads: Threads) -> Result<Self> {
        let config = LosslessConfig::new().with_threads(threads.count());
        benchmark_harness::apply!(config, settings:
            effort => with_effort,
            mode => with_mode,
            strategy => with_strategy,
            sectioned_trees => with_sectioned_trees,
            faster_decoding => with_faster_decoding,
        );
        // Sets several of those below. The ones that are given too win.
        let config = if settings.fast_decode == Some(true) {
            config.with_fast_decode()
        } else {
            config
        };
        benchmark_harness::apply!(config, settings:
            squeeze => with_squeeze,
            tree_sample_fraction => with_tree_learning_sample_fraction,
            lossy_palette => with_lossy_palette,
        );
        macro_rules! optional {
            ($config:ident: $($name:ident => $method:ident),* $(,)?) => {
                $(let $config = match settings.$name {
                    Some(value) => $config.$method(Some(value.into())),
                    None => $config,
                };)*
            };
        }
        optional!(config:
            group_size => with_modular_group_size,
            predictor => with_modular_predictor,
            palette_colors => with_modular_palette_colors,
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
        Ok(self
            .config
            .encode(pixels, *width, *height, PixelLayout::Rgb8)?)
    }
}

fn main() -> Result<()> {
    benchmark_harness::main::<Encoder>()
}
