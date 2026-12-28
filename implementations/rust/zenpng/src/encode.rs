use anyhow::Result;
use benchmark_harness::{Codec, Rgb, Threads, read_ppm};
use enough::Unstoppable;
use imgref::ImgRef;
use std::path::Path;
use zenpng::{Compression, EncodeConfig};

benchmark_harness::settings! {
    effort: u32, "upstream:EncodeConfig::with_compression", 0..=200;
    // Changes pixels: rounds away this many bits.
    near_lossless_bits: u8, "upstream:EncodeConfig::with_near_lossless_bits", 0..=4;
}

struct Encoder {
    photo: Rgb,
    config: EncodeConfig,
}

impl Codec for Encoder {
    type Settings = Settings;

    fn prepare(input: &Path, settings: Settings, threads: Threads) -> Result<Self> {
        let config = EncodeConfig::default().with_parallel(threads.count() > 1);
        benchmark_harness::apply!(config, settings: near_lossless_bits => with_near_lossless_bits);
        let mut config = config;
        config.max_threads = threads.count();
        if let Some(effort) = settings.effort {
            config.compression = Compression::Effort(effort);
        }
        Ok(Self {
            photo: read_ppm(input)?,
            config,
        })
    }

    fn run(&mut self) -> Result<Vec<u8>> {
        let pixels: &[rgb::Rgb<u8>] = bytemuck::cast_slice(&self.photo.pixels);
        let image = ImgRef::new(
            pixels,
            self.photo.width as usize,
            self.photo.height as usize,
        );
        Ok(zenpng::encode_rgb8(
            image,
            None,
            &self.config,
            &Unstoppable,
            &Unstoppable,
        )?)
    }
}

fn main() -> Result<()> {
    benchmark_harness::main::<Encoder>()
}
