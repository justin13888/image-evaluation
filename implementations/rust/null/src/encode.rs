use anyhow::Result;
use benchmark_harness::{Codec, NoSettings, Threads, read_ppm};
use std::path::Path;

/// Copies its input: what the harness itself costs.
struct Null {
    pixels: Vec<u8>,
}

impl Codec for Null {
    type Settings = NoSettings;

    fn prepare(input: &Path, _: NoSettings, _: Threads) -> Result<Self> {
        Ok(Self {
            pixels: read_ppm(input)?.pixels,
        })
    }

    fn run(&mut self) -> Result<Vec<u8>> {
        Ok(bench_null::copy(&self.pixels))
    }
}

fn main() -> Result<()> {
    benchmark_harness::main::<Null>()
}
