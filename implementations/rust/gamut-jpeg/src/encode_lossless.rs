use anyhow::Result;
use benchmark_harness::{Codec, Threads, read_ppm};
use gamut_jpeg::lossless::{LosslessEncoder, Predictor};
use std::path::Path;

benchmark_harness::settings! {
    predictor: Predictor, "upstream:LosslessEncoder::with_predictor", {
        "1" => Predictor::Left,
        "2" => Predictor::Above,
        "3" => Predictor::AboveLeft,
        "4" => Predictor::Plane,
        "5" => Predictor::LeftHalfGradient,
        "6" => Predictor::AboveHalfGradient,
        "7" => Predictor::Average,
    };
}

struct Encoder {
    width: usize,
    height: usize,
    samples: Vec<u16>,
    encoder: LosslessEncoder,
}

impl Codec for Encoder {
    type Settings = Settings;

    fn prepare(input: &Path, settings: Settings, _: Threads) -> Result<Self> {
        let photo = read_ppm(input)?;
        let encoder = LosslessEncoder::new();
        benchmark_harness::apply!(encoder, settings: predictor => with_predictor);
        Ok(Self {
            width: photo.width as usize,
            height: photo.height as usize,
            samples: photo.pixels.into_iter().map(u16::from).collect(),
            encoder,
        })
    }

    fn run(&mut self) -> Result<Vec<u8>> {
        Ok(self
            .encoder
            .encode(&self.samples, self.width, self.height, 3, 8)?)
    }
}

fn main() -> Result<()> {
    benchmark_harness::main::<Encoder>()
}
