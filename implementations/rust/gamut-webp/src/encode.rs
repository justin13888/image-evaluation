use anyhow::{Context, Result};
use benchmark_harness::{Args, BenchmarkImplementation};
use gamut_core::{Dimensions, EncodeImage, ImageRef, Rgb8};
use gamut_webp::{Effort, WebpEncoder};

struct GamutWebpEncodeBench;

struct BenchContext {
    rgb: Vec<u8>,
    dims: Dimensions,
    encoder: WebpEncoder,
}

impl BenchmarkImplementation for GamutWebpEncodeBench {
    fn name(&self) -> &'static str {
        "gamut-webp-encode"
    }

    fn prepare(&self, args: &Args) -> Result<Box<dyn std::any::Any>> {
        let (width, height, rgb) = benchmark_harness::decode_ppm_rgb8(&args.input)?;
        let dims = Dimensions::new(width, height)?;
        let quality = args.param_u32("quality", 75).min(100) as u8;
        // `method` is libwebp's 0-6 effort scale, which gamut shares.
        let effort = Effort::from_level(args.param_u32("method", 4).min(6) as u8)
            .context("method out of range")?;
        let encoder = WebpEncoder::lossy(quality).with_effort(effort);
        Ok(Box::new(BenchContext { rgb, dims, encoder }))
    }

    fn run(&self, _args: &Args, context: &mut dyn std::any::Any) -> Result<Vec<u8>> {
        let ctx = context
            .downcast_ref::<BenchContext>()
            .expect("Invalid context");

        let image = ImageRef::<Rgb8>::new(&ctx.rgb, ctx.dims)?;
        ctx.encoder
            .encode_to_vec(image)
            .context("gamut-webp-encode failed")
    }
}

fn main() -> Result<()> {
    benchmark_harness::main(GamutWebpEncodeBench)
}
