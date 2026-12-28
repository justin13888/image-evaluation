use anyhow::Result;
use benchmark_harness::{Codec, NoSettings, Threads, read_file, write_ppm};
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
        let (pixels, width, height) = zenwebp::oneshot::decode_rgb(&self.file)?;
        write_ppm(width, height, &pixels)
    }
}

fn main() -> Result<()> {
    benchmark_harness::main::<Decoder>()
}
