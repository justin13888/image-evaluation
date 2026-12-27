use anyhow::{Context, Result};
use benchmark_harness::{Args, BenchmarkImplementation};
use gamut_core::{Dimensions, EncodeImage, ImageRef, Rgb8};
use gamut_webp::{Effort, WebpConfig, WebpEncoder};
use std::num::NonZeroUsize;

struct GamutWebpLosslessEncodeBench;

struct BenchContext {
    rgb: Vec<u8>,
    dims: Dimensions,
    encoder: WebpEncoder,
}

impl BenchmarkImplementation for GamutWebpLosslessEncodeBench {
    fn name(&self) -> &'static str {
        "gamut-webp-lossless-encode"
    }

    fn prepare(&self, args: &Args) -> Result<Box<dyn std::any::Any>> {
        let (width, height, rgb) = benchmark_harness::decode_ppm_rgb8(&args.input)?;
        let dims = Dimensions::new(width, height)?;
        // As in libwebp, lossless `quality` is a search budget, not a fidelity.
        let mut config = WebpConfig::default();
        config.quality = args.param_u32("quality", 100).min(100) as u8;
        let effort = Effort::from_level(args.param_u32("method", 4).min(6) as u8)
            .context("method out of range")?;
        // `--threads 0` means all cores. The output does not depend on the count.
        let threads = match args.threads {
            0 => std::thread::available_parallelism()?,
            n => NonZeroUsize::new(n).expect("n is non-zero"),
        };
        let encoder = WebpEncoder::from_config(config)
            .with_effort(effort)
            .with_threads(threads);
        Ok(Box::new(BenchContext { rgb, dims, encoder }))
    }

    fn run(&self, _args: &Args, context: &mut dyn std::any::Any) -> Result<Vec<u8>> {
        let ctx = context
            .downcast_ref::<BenchContext>()
            .expect("Invalid context");

        let image = ImageRef::<Rgb8>::new(&ctx.rgb, ctx.dims)?;
        ctx.encoder
            .encode_to_vec(image)
            .context("gamut-webp-lossless-encode failed")
    }
}

fn main() -> Result<()> {
    benchmark_harness::main(GamutWebpLosslessEncodeBench)
}
