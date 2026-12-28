use anyhow::Result;
use benchmark_harness::{Codec, NoSettings, Rgb, Threads, read_ppm};
use gamut_core::{Dimensions, EncodeImage, ImageRef, Rgb8};
use gamut_jxl::{JxlEncoder, PureJxlEncoder};
use std::path::Path;

/// gamut's own encoder instead of libjxl. Lossless only, with one speed.
struct Encoder {
    photo: Rgb,
}

impl Codec for Encoder {
    type Settings = NoSettings;

    fn prepare(input: &Path, _: NoSettings, _: Threads) -> Result<Self> {
        Ok(Self {
            photo: read_ppm(input)?,
        })
    }

    fn run(&mut self) -> Result<Vec<u8>> {
        // Asked before libjxl, and it takes every lossless photo.
        let encoder = JxlEncoder::lossless().with_backend(PureJxlEncoder::new());
        let size = Dimensions::new(self.photo.width, self.photo.height)?;
        let image = ImageRef::<Rgb8>::new(&self.photo.pixels, size)?;
        Ok(encoder.encode_to_vec(image)?)
    }
}

fn main() -> Result<()> {
    benchmark_harness::main::<Encoder>()
}
