use anyhow::{Context, Result};
use benchmark_harness::{Codec, NoSettings, Threads, read_file, write_ppm};
use std::path::Path;
use zenjpeg::encoder::Unstoppable;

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
        let image = zenjpeg::decoder::Decoder::new().decode(&self.file, Unstoppable)?;
        let pixels = image.pixels_u8().context("not 8-bit")?;
        write_ppm(image.width(), image.height(), pixels)
    }
}

fn main() -> Result<()> {
    benchmark_harness::main::<Decoder>()
}
