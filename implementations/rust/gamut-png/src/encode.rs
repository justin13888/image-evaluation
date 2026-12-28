use anyhow::{Context, Result};
use benchmark_harness::{Codec, Rgb, Threads, read_ppm};
use gamut_core::{Dimensions, EncodeImage, ImageRef, Rgb8};
use gamut_png::{Effort, FilterStrategy, FilterType, Level, PngEncoder};
use std::path::Path;

benchmark_harness::settings! {
    // Sets the five below. Those that are given too win.
    effort: u8, "upstream:PngEncoder::with_effort", 0..=3;
    level: Level, "upstream:PngEncoder::with_level", {
        "store" => Level::Store,
        "fast" => Level::Fast,
        "default" => Level::Default,
        "best" => Level::Best,
    };
    deflate_passes: u8, "upstream:PngEncoder::with_deflate_passes", 0..=255;
    optimal_parse_limit: usize, "upstream:PngEncoder::with_optimal_parse_limit", 1..=1_073_741_824;
    filter: FilterStrategy, "upstream:PngEncoder::with_filter", {
        "none" => FilterStrategy::None,
        "sub" => FilterStrategy::Fixed(FilterType::Sub),
        "up" => FilterStrategy::Fixed(FilterType::Up),
        "average" => FilterStrategy::Fixed(FilterType::Average),
        "paeth" => FilterStrategy::Fixed(FilterType::Paeth),
        "min-sum-abs" => FilterStrategy::MinSumAbs,
        "min-entropy" => FilterStrategy::MinEntropy,
        "min-bigrams" => FilterStrategy::MinBigrams,
        "min-trial-deflate" => FilterStrategy::MinTrialDeflate,
        "brute-force" => FilterStrategy::BruteForce,
    };
    auto_reduce: bool, "upstream:PngEncoder::with_auto_reduce";
}

struct Encoder {
    photo: Rgb,
    encoder: PngEncoder,
}

impl Codec for Encoder {
    type Settings = Settings;

    fn prepare(input: &Path, settings: Settings, threads: Threads) -> Result<Self> {
        let encoder = PngEncoder::new().with_threads(threads.non_zero());
        let encoder = match settings.effort {
            Some(level) => {
                encoder.with_effort(Effort::from_level(level).context("no such effort")?)
            }
            None => encoder,
        };
        benchmark_harness::apply!(encoder, settings:
            level => with_level,
            deflate_passes => with_deflate_passes,
            optimal_parse_limit => with_optimal_parse_limit,
            filter => with_filter,
            auto_reduce => with_auto_reduce,
        );
        Ok(Self {
            photo: read_ppm(input)?,
            encoder,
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
