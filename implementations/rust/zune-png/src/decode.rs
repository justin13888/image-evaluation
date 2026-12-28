use anyhow::{Context, Result, anyhow, bail};
use benchmark_harness::{Codec, NoSettings, Threads, read_file, write_ppm};
use std::io::Cursor;
use std::path::Path;
use zune_core::result::DecodingResult;
use zune_png::PngDecoder;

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
        let mut decoder = PngDecoder::new(Cursor::new(&self.file));
        let samples = match decoder.decode().map_err(|error| anyhow!("{error:?}"))? {
            DecodingResult::U8(samples) => samples,
            // The high byte, as the other decoders do.
            DecodingResult::U16(samples) => samples.iter().map(|&s| (s >> 8) as u8).collect(),
            _ => bail!("not 8 or 16 bits per sample"),
        };
        let (width, height) = decoder.dimensions().context("no dimensions")?;
        let rgb = to_rgb(samples, width * height)?;
        write_ppm(width as u32, height as u32, &rgb)
    }
}

/// The decoder returns the file's own channels: grey, grey and alpha, RGB or RGBA.
fn to_rgb(samples: Vec<u8>, pixels: usize) -> Result<Vec<u8>> {
    Ok(match samples.len().checked_div(pixels) {
        Some(1) => samples.iter().flat_map(|&grey| [grey; 3]).collect(),
        Some(2) => samples.chunks(2).flat_map(|p| [p[0]; 3]).collect(),
        Some(3) => samples,
        Some(4) => samples.chunks(4).flat_map(|p| [p[0], p[1], p[2]]).collect(),
        _ => bail!("{} samples for {pixels} pixels", samples.len()),
    })
}

fn main() -> Result<()> {
    benchmark_harness::main::<Decoder>()
}
