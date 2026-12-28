use anyhow::{Context, Result, ensure};
use benchmark_harness::{Codec, NoSettings, Threads, read_file, write_ppm};
use std::io::Cursor;
use std::path::Path;
use zune_core::colorspace::ColorSpace;
use zune_jpeg::JpegDecoder;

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
        let mut decoder = JpegDecoder::new(Cursor::new(&self.file));
        let pixels = decoder.decode()?;
        let (width, height) = decoder.dimensions().context("no dimensions")?;
        ensure!(
            decoder.output_colorspace() == Some(ColorSpace::RGB),
            "{:?} is not RGB",
            decoder.output_colorspace()
        );
        write_ppm(width as u32, height as u32, &pixels)
    }
}

fn main() -> Result<()> {
    benchmark_harness::main::<Decoder>()
}
