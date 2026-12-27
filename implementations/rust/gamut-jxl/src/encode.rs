use anyhow::{Context, Result};
use benchmark_harness::{Args, BenchmarkImplementation};
use gamut_core::{Dimensions, EncodeImage, ImageRef, Rgb8};
use gamut_jxl::{Distance, Effort, JxlEncoder, ModularMode};

struct GamutJxlEncodeBench;

struct BenchContext {
    rgb: Vec<u8>,
    dims: Dimensions,
    encoder: JxlEncoder,
}

impl BenchmarkImplementation for GamutJxlEncodeBench {
    fn name(&self) -> &'static str {
        "gamut-jxl-encode"
    }

    fn prepare(&self, args: &Args) -> Result<Box<dyn std::any::Any>> {
        let (width, height, rgb) = benchmark_harness::decode_ppm_rgb8(&args.input)?;
        let dims = Dimensions::new(width, height)?;
        let distance = args.param_f32("distance", 1.0);
        let effort =
            Effort::from_level(args.param_u32("effort", 7) as u8).context("effort must be 1-10")?;
        // Distance 0 is true lossless, a separate mode in both libjxl and gamut.
        let encoder = if distance <= 0.0 {
            JxlEncoder::lossless()
        } else {
            let modular = match args.param_str("modular", "-1").as_str() {
                "-1" => ModularMode::Auto,
                "0" => ModularMode::VarDct,
                "1" => ModularMode::Modular,
                other => anyhow::bail!("Unknown modular: {other}"),
            };
            JxlEncoder::lossy(Distance::new(distance)?).with_modular(modular)
        };
        let encoder = encoder.with_effort(effort);
        Ok(Box::new(BenchContext { rgb, dims, encoder }))
    }

    fn run(&self, _args: &Args, context: &mut dyn std::any::Any) -> Result<Vec<u8>> {
        let ctx = context
            .downcast_ref::<BenchContext>()
            .expect("Invalid context");

        let image = ImageRef::<Rgb8>::new(&ctx.rgb, ctx.dims)?;
        ctx.encoder
            .encode_to_vec(image)
            .context("gamut-jxl-encode failed")
    }
}

fn main() -> Result<()> {
    benchmark_harness::main(GamutJxlEncodeBench)
}
