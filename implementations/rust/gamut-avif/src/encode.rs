use anyhow::{Context, Result};
use benchmark_harness::{Args, BenchmarkImplementation};
use gamut_avif::{AvifEncoder, ChromaSubsampling, Effort};
use gamut_core::{Dimensions, EncodeImage, ImageRef, Rgb8};
use std::num::NonZeroUsize;

struct GamutAvifEncodeBench;

struct BenchContext {
    rgb: Vec<u8>,
    dims: Dimensions,
    encoder: AvifEncoder,
}

impl BenchmarkImplementation for GamutAvifEncodeBench {
    fn name(&self) -> &'static str {
        "gamut-avif-encode"
    }

    fn prepare(&self, args: &Args) -> Result<Box<dyn std::any::Any>> {
        let (width, height, rgb) = benchmark_harness::decode_ppm_rgb8(&args.input)?;
        let dims = Dimensions::new(width, height)?;
        let quality = args.param_u32("quality", 65).min(100) as u8;
        let effort = u8::try_from(args.param_u32("effort", 2))
            .ok()
            .and_then(Effort::from_level)
            .context("effort must be 0-3")?;
        let chroma = match args.param_str("chroma", "420").as_str() {
            "420" => ChromaSubsampling::Cs420,
            "444" => ChromaSubsampling::Cs444,
            other => anyhow::bail!("Unknown chroma: {other}"),
        };
        // `--threads 0` means all cores. Threads only help a tiled image, and one
        // tile is the default here as in libavif, so the count makes no difference.
        let threads = match args.threads {
            0 => std::thread::available_parallelism()?,
            n => NonZeroUsize::new(n).expect("n is non-zero"),
        };
        let encoder = AvifEncoder::lossy(quality)
            .with_effort(effort)
            .with_chroma(chroma)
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
            .context("gamut-avif-encode failed")
    }
}

fn main() -> Result<()> {
    benchmark_harness::main(GamutAvifEncodeBench)
}
