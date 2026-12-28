use anyhow::{Result, anyhow};
use benchmark_harness::{Codec, Rgb, Threads, read_ppm};
use std::path::Path;
use zune_core::bit_depth::BitDepth;
use zune_core::colorspace::ColorSpace;
use zune_core::options::EncoderOptions;
use zune_jpegxl::JxlSimpleEncoder;

benchmark_harness::settings! {
    effort: u8, "upstream:EncoderOptions::set_effort", 0..=127;
}

struct Encoder {
    photo: Rgb,
    options: EncoderOptions,
}

impl Codec for Encoder {
    type Settings = Settings;

    fn prepare(input: &Path, settings: Settings, threads: Threads) -> Result<Self> {
        let photo = read_ppm(input)?;
        let (width, height) = (photo.width as usize, photo.height as usize);
        let options = EncoderOptions::new(width, height, ColorSpace::RGB, BitDepth::Eight)
            .set_num_threads(u8::try_from(threads.count()).unwrap_or(u8::MAX));
        benchmark_harness::apply!(options, settings: effort => set_effort);
        Ok(Self { photo, options })
    }

    fn run(&mut self) -> Result<Vec<u8>> {
        let mut output = Vec::new();
        JxlSimpleEncoder::new(&self.photo.pixels, self.options)
            .encode(&mut output)
            .map_err(|error| anyhow!("{error:?}"))?;
        Ok(output)
    }
}

fn main() -> Result<()> {
    benchmark_harness::main::<Encoder>()
}
