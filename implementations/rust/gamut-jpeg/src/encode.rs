use anyhow::{Context, Result};
use benchmark_harness::{Args, BenchmarkImplementation};
use gamut_core::{Dimensions, EncodeImage, ImageRef, Rgb8};
use gamut_jpeg::{
    jpegli_quality_to_distance, ChromaSubsampling, JpegColorMode, JpegEncoder, JpegliConfig,
    Process, ProgressiveScript, RdOptimization,
};

struct GamutJpegEncodeBench;

struct BenchContext {
    rgb: Vec<u8>,
    dims: Dimensions,
    encoder: JpegEncoder,
}

impl BenchmarkImplementation for GamutJpegEncodeBench {
    fn name(&self) -> &'static str {
        "gamut-jpeg-encode"
    }

    fn prepare(&self, args: &Args) -> Result<Box<dyn std::any::Any>> {
        let (width, height, rgb) = benchmark_harness::decode_ppm_rgb8(&args.input)?;
        let dims = Dimensions::new(width, height)?;
        let quality = args.param_u32("quality", 80).clamp(1, 100) as u8;
        let subsampling = match args.param_str("subsampling", "420").as_str() {
            "444" => ChromaSubsampling::Cs444,
            "422" => ChromaSubsampling::Cs422,
            "440" => ChromaSubsampling::Cs440,
            "420" => ChromaSubsampling::Cs420,
            other => anyhow::bail!("Unknown subsampling: {other}"),
        };
        // Both processes fit their Huffman tables to the image, as every other
        // JPEG encoder here does.
        let process = if args.param_bool("progressive", true) {
            Process::Progressive(ProgressiveScript::Mozjpeg)
        } else {
            Process::Optimized
        };
        let color_mode = match args.param_str("color", "ycbcr").as_str() {
            "xyb" => JpegColorMode::Xyb,
            "ycbcr" => JpegColorMode::Ycbcr,
            other => anyhow::bail!("Unknown color: {other}"),
        };
        // gamut has two quantization pipelines: jpegli's distance-driven tables
        // with adaptive quantization, and libjpeg's quality scale with trellis.
        let encoder = JpegEncoder::new()
            .with_subsampling(subsampling)
            .with_process(process)
            .with_color_mode(color_mode);
        let encoder = match args.param_str("quantization", "jpegli").as_str() {
            "jpegli" => encoder.with_jpegli(
                JpegliConfig::new(jpegli_quality_to_distance(quality))?
                    // gamut rejects adaptive quantization in XYB mode.
                    .with_adaptive_quantization(color_mode == JpegColorMode::Ycbcr),
            ),
            "trellis" => encoder
                .with_quality(quality)
                .with_rd_optimization(RdOptimization::TrellisAdaptive),
            other => anyhow::bail!("Unknown quantization: {other}"),
        };
        Ok(Box::new(BenchContext { rgb, dims, encoder }))
    }

    fn run(&self, _args: &Args, context: &mut dyn std::any::Any) -> Result<Vec<u8>> {
        let ctx = context
            .downcast_ref::<BenchContext>()
            .expect("Invalid context");

        let image = ImageRef::<Rgb8>::new(&ctx.rgb, ctx.dims)?;
        ctx.encoder
            .encode_to_vec(image)
            .context("gamut-jpeg-encode failed")
    }
}

fn main() -> Result<()> {
    benchmark_harness::main(GamutJpegEncodeBench)
}
