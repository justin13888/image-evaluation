use anyhow::{Context, Result};
use benchmark_harness::{Args, BenchmarkImplementation};
use gamut_core::{DecodeImage, ImageBuf, Rgb8};
use gamut_jpeg::JpegDecoder;

struct GamutJpegDecodeBench;

struct BenchContext {
    input_data: Vec<u8>,
}

impl BenchmarkImplementation for GamutJpegDecodeBench {
    fn name(&self) -> &'static str {
        "gamut-jpeg-decode"
    }

    fn prepare(&self, args: &Args) -> Result<Box<dyn std::any::Any>> {
        let input_data = std::fs::read(&args.input).context("Failed to read input file")?;
        Ok(Box::new(BenchContext { input_data }))
    }

    fn run(&self, _args: &Args, context: &mut dyn std::any::Any) -> Result<Vec<u8>> {
        let ctx = context
            .downcast_ref::<BenchContext>()
            .expect("Invalid context");

        let image: ImageBuf<Rgb8> = JpegDecoder::new()
            .decode_image(&ctx.input_data)
            .context("gamut-jpeg decode failed")?;
        let dims = image.dimensions();
        benchmark_harness::encode_ppm_rgb8(dims.width(), dims.height(), image.as_samples())
    }
}

fn main() -> Result<()> {
    benchmark_harness::main(GamutJpegDecodeBench)
}
