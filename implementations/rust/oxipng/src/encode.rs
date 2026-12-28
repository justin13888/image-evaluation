use anyhow::{Result, ensure};
use benchmark_harness::{Codec, Rgb, Threads, read_ppm};
use oxipng::{BitDepth, ColorType, Deflater, FilterStrategy, Options, RawImage, ZopfliOptions};
use std::num::NonZeroU64;
use std::path::Path;

benchmark_harness::settings! {
    // Sets the filters and compression below. Those that are given too win.
    level: u8, "upstream:Options::from_preset", 0..=6;
    compression: u8, "upstream:Options::deflater Deflater", 0..=12;
    // Use Zopfli, with this many iterations.
    zopfli: u64, "upstream:Options::deflater Deflater", 1..=1000;
    // Try only this filter.
    filter: FilterStrategy, "upstream:Options::filters", {
        "none" => FilterStrategy::NONE,
        "sub" => FilterStrategy::SUB,
        "up" => FilterStrategy::UP,
        "average" => FilterStrategy::AVERAGE,
        "paeth" => FilterStrategy::PAETH,
        "min-sum" => FilterStrategy::MinSum,
        "entropy" => FilterStrategy::Entropy,
        "bigrams" => FilterStrategy::Bigrams,
        "big-ent" => FilterStrategy::BigEnt,
    };
    fast_evaluation: bool, "upstream:Options::fast_evaluation";
    interlace: bool, "upstream:Options::interlace";
}

struct Encoder {
    photo: Rgb,
    options: Options,
}

impl Codec for Encoder {
    type Settings = Settings;

    fn prepare(input: &Path, settings: Settings, _: Threads) -> Result<Self> {
        let mut options = settings
            .level
            .map_or_else(Options::default, Options::from_preset);
        ensure!(
            settings.compression.is_none() || settings.zopfli.is_none(),
            "give either compression or zopfli"
        );
        if let Some(compression) = settings.compression {
            options.deflater = Deflater::Libdeflater { compression };
        }
        if let Some(iteration_count) = settings.zopfli.and_then(NonZeroU64::new) {
            options.deflater = Deflater::Zopfli(ZopfliOptions {
                iteration_count,
                ..Default::default()
            });
        }
        if let Some(filter) = settings.filter.clone() {
            options.filters = std::iter::once(filter).collect();
        }
        benchmark_harness::assign!(options, settings: fast_evaluation, interlace);
        Ok(Self {
            photo: read_ppm(input)?,
            options,
        })
    }

    fn run(&mut self) -> Result<Vec<u8>> {
        // RawImage takes the pixels. Copying them is quick next to the rest.
        let image = RawImage::new(
            self.photo.width,
            self.photo.height,
            ColorType::RGB {
                transparent_color: None,
            },
            BitDepth::Eight,
            self.photo.pixels.clone(),
        )?;
        Ok(image.create_optimized_png(&self.options)?)
    }
}

fn main() -> Result<()> {
    benchmark_harness::main::<Encoder>()
}
