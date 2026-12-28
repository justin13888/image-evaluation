use anyhow::Result;
use benchmark_harness::{Codec, NoSettings, Threads, read_file, write_ppm};
use gamut_core::{DecodeImage, ImageBuf, Rgb8};
use gamut_webp::WebpDecoder;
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
        let image: ImageBuf<Rgb8> = WebpDecoder::new().decode_image(&self.file)?;
        let size = image.dimensions();
        write_ppm(size.width(), size.height(), image.as_samples())
    }
}

fn main() -> Result<()> {
    benchmark_harness::main::<Decoder>()
}
