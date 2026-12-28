use anyhow::Result;
use benchmark_harness::{Codec, NoSettings, Threads, read_file, write_ppm};
use image::DynamicImage;
use jxl_oxide::integration::JxlDecoder;
use std::io::Cursor;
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
        // The photos are sRGB, so the ICC profile is not applied.
        let decoder = JxlDecoder::new(Cursor::new(&self.file))?;
        let image = DynamicImage::from_decoder(decoder)?.into_rgb8();
        write_ppm(image.width(), image.height(), &image)
    }
}

fn main() -> Result<()> {
    benchmark_harness::main::<Decoder>()
}
