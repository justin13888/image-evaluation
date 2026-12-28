use anyhow::Result;
use benchmark_harness::{Codec, NoSettings, Threads, read_file};
use std::path::Path;

/// Copies its input: what the harness itself costs.
struct Null {
    file: Vec<u8>,
}

impl Codec for Null {
    type Settings = NoSettings;

    fn prepare(input: &Path, _: NoSettings, _: Threads) -> Result<Self> {
        Ok(Self {
            file: read_file(input)?,
        })
    }

    fn run(&mut self) -> Result<Vec<u8>> {
        Ok(bench_null::copy(&self.file))
    }
}

fn main() -> Result<()> {
    benchmark_harness::main::<Null>()
}
