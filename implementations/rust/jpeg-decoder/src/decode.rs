use anyhow::{Context, Result, ensure};
use benchmark_harness::{Codec, NoSettings, Threads, read_file, write_ppm};
use jpeg_decoder::PixelFormat;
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
        let mut decoder = jpeg_decoder::Decoder::new(self.file.as_slice());
        let pixels = decoder.decode()?;
        let info = decoder.info().context("no image info")?;
        ensure!(
            info.pixel_format == PixelFormat::RGB24,
            "{:?} is not RGB",
            info.pixel_format
        );
        write_ppm(info.width.into(), info.height.into(), &pixels)
    }
}

fn main() -> Result<()> {
    benchmark_harness::main::<Decoder>()
}
