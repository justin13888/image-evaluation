use anyhow::{bail, Context, Result};
use benchmark_harness::{Args, BenchmarkImplementation};
use jxl::api::{
    Event, JxlColorType, JxlDataFormat, JxlDecoder, JxlDecoderOptions, JxlOutputBuffer,
    JxlPixelFormat,
};
use std::fs;

struct JxlRsBench;

struct BenchContext {
    input_data: Vec<u8>,
}

impl BenchmarkImplementation for JxlRsBench {
    fn name(&self) -> &'static str {
        "jxl-rs-decode"
    }

    fn prepare(&self, args: &Args) -> Result<Box<dyn std::any::Any>> {
        let input_data = fs::read(&args.input).context("Failed to read input file")?;

        Ok(Box::new(BenchContext { input_data }))
    }

    fn run(&self, _args: &Args, context: &mut dyn std::any::Any) -> Result<Vec<u8>> {
        let ctx = context
            .downcast_ref::<BenchContext>()
            .expect("Invalid context");

        // The whole file is in memory, so the decoder never needs more input.
        let mut input: &[u8] = &ctx.input_data;

        // Stage 1: decode the image header to obtain basic info.
        let mut decoder = JxlDecoder::new(JxlDecoderOptions::default());
        decoder.process(&mut input, None, None)?;
        let (width, height) = decoder
            .basic_info()
            .context("JXL input truncated (header)")?
            .size;

        // Request interleaved 8-bit RGB and ignore any extra channels (e.g. alpha),
        // mirroring jxl-oxide's `to_rgb8()` so decoders are compared on the same output.
        let extra_channel_format = decoder
            .current_pixel_format()
            .context("JXL pixel format unavailable after the header")?
            .extra_channel_format
            .iter()
            .map(|_| None)
            .collect();
        decoder.set_pixel_format(JxlPixelFormat {
            color_type: JxlColorType::Rgb,
            color_data_format: Some(JxlDataFormat::U8 { bit_depth: 8 }),
            extra_channel_format,
        })?;

        // Stage 2: read the frame header.
        if let Event::NeedMoreInput { .. } = decoder.process(&mut input, None, None)? {
            bail!("JXL input truncated (frame header)");
        }

        // Stage 3: decode the frame's pixels straight into one contiguous RGB buffer.
        let bytes_per_row = width * JxlColorType::Rgb.samples_per_pixel();
        let mut rgb = vec![0u8; bytes_per_row * height];
        let mut buffers = [JxlOutputBuffer::new(&mut rgb, height, bytes_per_row)];
        if let Event::NeedMoreInput { .. } =
            decoder.process(&mut input, Some(&mut buffers), None)?
        {
            bail!("JXL input truncated (frame data)");
        }

        benchmark_harness::encode_ppm_rgb8(width as u32, height as u32, &rgb)
    }
}

fn main() -> Result<()> {
    benchmark_harness::main(JxlRsBench)
}
