use anyhow::Result;
use benchmark_harness::{Codec, Rgb, Threads, read_ppm};
use gamut_core::{Dimensions, EncodeImage, ImageRef, Rgb8};
use gamut_jxl::{Distance, JxlEncoder};
use gamut_meridian::MeridianEncoder;
use std::path::Path;

benchmark_harness::settings! {
    // Outside this range Meridian declines, and gamut-jxl would use libjxl without
    // saying so. The same goes for any frame setting, so none is offered.
    distance: f32, "upstream:DISTANCES", 0.5..=2.0;
}

struct Encoder {
    photo: Rgb,
    encoder: JxlEncoder,
}

impl Codec for Encoder {
    type Settings = Settings;

    fn prepare(input: &Path, settings: Settings, _: Threads) -> Result<Self> {
        let distance = Distance::new(settings.distance.unwrap_or(1.0))?;
        Ok(Self {
            photo: read_ppm(input)?,
            encoder: JxlEncoder::lossy(distance).with_backend(MeridianEncoder::new()),
        })
    }

    fn run(&mut self) -> Result<Vec<u8>> {
        let size = Dimensions::new(self.photo.width, self.photo.height)?;
        let image = ImageRef::<Rgb8>::new(&self.photo.pixels, size)?;
        Ok(self.encoder.encode_to_vec(image)?)
    }
}

fn main() -> Result<()> {
    benchmark_harness::main::<Encoder>()
}
