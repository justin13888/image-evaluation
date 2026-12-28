use anyhow::{Context, Result};
use benchmark_harness::{Codec, NoSettings, Threads, read_file, write_ppm};
use std::path::Path;
use zenjxl::decode_with_parallel;
use zenpixels::{AlphaMode, PixelFormat, SampleLayout};
use zenpixels_convert::{ConvertPolicy, PixelConvertExt};

struct Decoder {
    file: Vec<u8>,
    parallel: bool,
}

impl Codec for Decoder {
    type Settings = NoSettings;

    fn prepare(input: &Path, _: NoSettings, threads: Threads) -> Result<Self> {
        Ok(Self {
            file: read_file(input)?,
            parallel: threads.count() != 1,
        })
    }

    fn run(&mut self) -> Result<Vec<u8>> {
        let image = decode_with_parallel(
            &self.file,
            None,
            &[PixelFormat::RGB8_SRGB],
            Some(self.parallel),
        )?
        .pixels;
        let rgb = SampleLayout::RGB8;
        // Only repacks the samples. The colours stay as they are in the file.
        let image = if image.format().layout() == rgb {
            image
        } else {
            image.convert_to_layout(rgb, AlphaMode::None, &ConvertPolicy::permissive())?
        };
        let pixels = image.as_contiguous_bytes().context("rows have padding")?;
        write_ppm(image.width(), image.height(), pixels)
    }
}

fn main() -> Result<()> {
    benchmark_harness::main::<Decoder>()
}
