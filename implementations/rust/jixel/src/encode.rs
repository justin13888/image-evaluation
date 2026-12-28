use anyhow::{Context, Result};
use benchmark_harness::{Args, BenchmarkImplementation};
use jixel::{EncodeConfig, Speed};

struct JixelEncodeBench;

struct BenchContext {
    rgb: Vec<u8>,
    width: usize,
    height: usize,
    config: EncodeConfig,
}

/// jixel names its speeds instead of numbering them. Counting from 1 (fastest)
/// makes `effort` run the same way as libjxl's, but the steps are not the same.
fn speed_from_effort(effort: u32) -> Option<Speed> {
    Some(match effort {
        1 => Speed::UltraFast,
        2 => Speed::Fastest,
        3 => Speed::Fast,
        4 => Speed::Medium,
        5 => Speed::MediumSlow,
        6 => Speed::Slow,
        7 => Speed::ExtraSlow,
        _ => return None,
    })
}

impl BenchmarkImplementation for JixelEncodeBench {
    fn name(&self) -> &'static str {
        "jixel-encode"
    }

    fn prepare(&self, args: &Args) -> Result<Box<dyn std::any::Any>> {
        let (width, height, rgb) = benchmark_harness::decode_ppm_rgb8(&args.input)?;
        let distance = args.param_f32("distance", 1.0);
        let speed = speed_from_effort(args.param_u32("effort", 3)).context("effort must be 1-7")?;
        let threads = match args.threads {
            0 => std::thread::available_parallelism()?.get(),
            n => n,
        };
        let config = EncodeConfig::default()
            .with_speed(speed)
            .with_num_threads(threads);
        // Distance 0 is true lossless, a separate mode, as in the other encoders.
        let config = if distance <= 0.0 {
            config.with_lossless(true)
        } else {
            config.with_distance(distance)
        };
        Ok(Box::new(BenchContext {
            rgb,
            width: width as usize,
            height: height as usize,
            config,
        }))
    }

    fn run(&self, _args: &Args, context: &mut dyn std::any::Any) -> Result<Vec<u8>> {
        let ctx = context
            .downcast_ref::<BenchContext>()
            .expect("Invalid context");

        jixel::encode_image(&ctx.rgb, ctx.width, ctx.height, &ctx.config)
            .context("jixel-encode failed")
    }
}

fn main() -> Result<()> {
    benchmark_harness::main(JixelEncodeBench)
}
