use anyhow::{Context, Result};
use benchmark_harness::{Codec, NoSettings, Threads, read_file, write_ppm};
use enough::Unstoppable;
use std::path::Path;
use zenpixels_convert::PixelConvertExt as _;
use zenpng::PngDecodeConfig;

struct Decoder {
    file: Vec<u8>,
    config: PngDecodeConfig,
}

impl Codec for Decoder {
    type Settings = NoSettings;

    fn prepare(input: &Path, _: NoSettings, threads: Threads) -> Result<Self> {
        Ok(Self {
            file: read_file(input)?,
            // Left alone, it takes a second thread for photos.
            config: PngDecodeConfig::default().with_max_threads(threads.count()),
        })
    }

    fn run(&mut self) -> Result<Vec<u8>> {
        let image = zenpng::decode(&self.file, &self.config, &Unstoppable)?;
        // The decoder returns the file's own pixel layout.
        let rgb = image.pixels.to_rgb8_if_opaque()?;
        let pixels = rgb.as_contiguous_bytes().context("rows have gaps")?;
        write_ppm(image.info.width, image.info.height, pixels)
    }
}

fn main() -> Result<()> {
    benchmark_harness::main::<Decoder>()
}
