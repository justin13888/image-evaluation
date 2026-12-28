use anyhow::{Context, Result};
use benchmark_harness::{Args, BenchmarkImplementation};
use gamut_avif::{AvifDecoder, ChromaSubsampling, DecodedFrame};
use gamut_core::{DecodeImage, ImageBuf, Rgb8};

/// The decoded YCbCr planes, before any colour conversion, in the format
/// `encode_ycbcr_planes` in harness/cpp/avif_decode_impl.hpp describes.
fn encode_ycbcr_planes(frame: &DecodedFrame) -> Result<Vec<u8>> {
    let chroma = match frame.chroma() {
        ChromaSubsampling::Cs420 => "420",
        ChromaSubsampling::Cs422 => "422",
        ChromaSubsampling::Cs444 => "444",
        ChromaSubsampling::Cs400 => "400",
        other => anyhow::bail!("AV1 has no chroma subsampling {other:?}"),
    };
    let depth = frame.bit_depth();
    let mut output = format!(
        "YCBCR {} {} {depth} {chroma}\n",
        frame.width(),
        frame.height()
    )
    .into_bytes();
    for plane in [frame.y(), frame.cb(), frame.cr()] {
        if depth > 8 {
            output.extend(plane.iter().flat_map(|sample| sample.to_le_bytes()));
        } else {
            for &sample in plane {
                output.push(u8::try_from(sample).context("sample exceeds its bit depth")?);
            }
        }
    }
    Ok(output)
}

struct GamutAvifDecodeBench;

struct BenchContext {
    input_data: Vec<u8>,
    /// Correctness check only: never set when timing.
    planes: bool,
}

impl BenchmarkImplementation for GamutAvifDecodeBench {
    fn name(&self) -> &'static str {
        "gamut-avif-decode"
    }

    fn prepare(&self, args: &Args) -> Result<Box<dyn std::any::Any>> {
        let input_data = std::fs::read(&args.input).context("Failed to read input file")?;
        Ok(Box::new(BenchContext {
            input_data,
            planes: args.param_bool("planes", false),
        }))
    }

    fn run(&self, _args: &Args, context: &mut dyn std::any::Any) -> Result<Vec<u8>> {
        let ctx = context
            .downcast_ref::<BenchContext>()
            .expect("Invalid context");

        if ctx.planes {
            let frame = AvifDecoder::new()
                .decode_planar(&ctx.input_data)
                .context("gamut-avif planar decode failed")?;
            return encode_ycbcr_planes(&frame);
        }

        let image: ImageBuf<Rgb8> = AvifDecoder::new()
            .decode_image(&ctx.input_data)
            .context("gamut-avif decode failed")?;
        let dims = image.dimensions();
        benchmark_harness::encode_ppm_rgb8(dims.width(), dims.height(), image.as_samples())
    }
}

fn main() -> Result<()> {
    benchmark_harness::main(GamutAvifDecodeBench)
}
