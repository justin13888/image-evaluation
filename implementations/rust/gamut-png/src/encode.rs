use anyhow::{Context, Result};
use benchmark_harness::{Args, BenchmarkImplementation};
use gamut_core::{Dimensions, EncodeImage, ImageRef, Rgb8};
use gamut_png::{Effort, PngEncoder};
use std::num::NonZeroUsize;

struct GamutPngEncodeBench;

struct BenchContext {
    rgb: Vec<u8>,
    dims: Dimensions,
    encoder: PngEncoder,
}

impl BenchmarkImplementation for GamutPngEncodeBench {
    fn name(&self) -> &'static str {
        "gamut-png-encode"
    }

    fn prepare(&self, args: &Args) -> Result<Box<dyn std::any::Any>> {
        let (width, height, rgb) = benchmark_harness::decode_ppm_rgb8(&args.input)?;
        let dims = Dimensions::new(width, height)?;
        let effort = match args.param_u32("effort", 1) {
            0 => Effort::Fast,
            1 => Effort::Balanced,
            2 => Effort::Small,
            3 => Effort::Smallest,
            other => anyhow::bail!("Unknown effort: {other}"),
        };
        // `--threads 0` means all cores. The output does not depend on the count.
        let threads = match args.threads {
            0 => std::thread::available_parallelism()?,
            n => NonZeroUsize::new(n).expect("n is non-zero"),
        };
        let encoder = PngEncoder::new().with_effort(effort).with_threads(threads);
        Ok(Box::new(BenchContext { rgb, dims, encoder }))
    }

    fn run(&self, _args: &Args, context: &mut dyn std::any::Any) -> Result<Vec<u8>> {
        let ctx = context
            .downcast_ref::<BenchContext>()
            .expect("Invalid context");

        let image = ImageRef::<Rgb8>::new(&ctx.rgb, ctx.dims)?;
        ctx.encoder
            .encode_to_vec(image)
            .context("gamut-png-encode failed")
    }
}

fn main() -> Result<()> {
    benchmark_harness::main(GamutPngEncodeBench)
}
