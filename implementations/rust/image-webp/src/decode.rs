use anyhow::Result;
use benchmark_harness::{Codec, NoSettings, Threads, read_file, write_ppm};
use image::{ImageFormat, load_from_memory_with_format};
use std::path::Path;

struct Decoder {
    file: Vec<u8>,
}

impl Codec for Decoder {
    type Settings = NoSettings;

    fn prepare(input: &Path, _: NoSettings, _: Threads) -> Result<Self> {
        Ok(Self {
            file: read_file(input)?,
        })
    }

    fn run(&mut self) -> Result<Vec<u8>> {
        let image = load_from_memory_with_format(&self.file, ImageFormat::WebP)?.into_rgb8();
        write_ppm(image.width(), image.height(), &image)
    }
}

fn main() -> Result<()> {
    benchmark_harness::main::<Decoder>()
}
