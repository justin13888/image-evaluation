use anyhow::{Context, Result, bail};
use benchmark_harness::{Codec, Rgb, Threads, read_ppm};
use gamut_avif::{
    AvifEncoder, BitDepth, ChromaSubsampling, ColorRange, Effort, MatrixCoefficients, Tiling,
};
use gamut_core::{Dimensions, EncodeImage, ImageRef, Rgb8};
use std::path::Path;

benchmark_harness::settings! {
    lossless: bool, "upstream:AvifEncoder::lossless AvifEncoder::with_mode";
    quality: u8, "upstream:AvifEncoder::lossy AvifEncoder::with_quality", 0..=100;
    effort: u8, "upstream:AvifEncoder::with_effort", 0..=3;
    chroma: ChromaSubsampling, "upstream:AvifEncoder::with_chroma", {
        "420" => ChromaSubsampling::Cs420,
        "422" => ChromaSubsampling::Cs422,
        "444" => ChromaSubsampling::Cs444,
    };
    matrix: MatrixCoefficients, "upstream:AvifEncoder::with_matrix", {
        "identity" => MatrixCoefficients::Identity,
        "bt709" => MatrixCoefficients::Bt709,
        "bt601" => MatrixCoefficients::Bt601,
        "ycgco" => MatrixCoefficients::YCgCo,
    };
    range: ColorRange, "upstream:AvifEncoder::with_range",
        {"limited" => ColorRange::Limited, "full" => ColorRange::Full};
    depth: BitDepth, "upstream:AvifEncoder::with_bit_depth",
        {"8" => BitDepth::Eight, "10" => BitDepth::Ten, "12" => BitDepth::Twelve};
    auto_tiling: bool, "upstream:AvifEncoder::with_auto_tiling";
    tile_cols_log2: u8, "upstream:AvifEncoder::with_tiling", 0..=6;
    tile_rows_log2: u8, "upstream:AvifEncoder::with_tiling", 0..=6;
}

struct Encoder {
    photo: Rgb,
    encoder: AvifEncoder,
}

impl Codec for Encoder {
    type Settings = Settings;

    fn prepare(input: &Path, settings: Settings, threads: Threads) -> Result<Self> {
        let encoder = match (settings.lossless, settings.quality) {
            (Some(true), None) => AvifEncoder::lossless(),
            (None | Some(false), Some(quality)) => AvifEncoder::lossy(quality),
            _ => bail!("give either quality or lossless=true"),
        }
        .with_threads(threads.non_zero());
        let encoder = match settings.effort {
            Some(level) => {
                encoder.with_effort(Effort::from_level(level).context("no such effort")?)
            }
            None => encoder,
        };
        let encoder = match (settings.tile_cols_log2, settings.tile_rows_log2) {
            (None, None) => encoder,
            (cols, rows) => encoder.with_tiling(Tiling::new(cols.unwrap_or(0), rows.unwrap_or(0))),
        };
        benchmark_harness::apply!(encoder, settings:
            chroma => with_chroma,
            matrix => with_matrix,
            range => with_range,
            depth => with_bit_depth,
            auto_tiling => with_auto_tiling,
        );
        Ok(Self {
            photo: read_ppm(input)?,
            encoder,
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
