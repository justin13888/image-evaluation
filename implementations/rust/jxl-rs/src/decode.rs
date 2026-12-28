use anyhow::{Context, Result, bail};
use benchmark_harness::{Codec, NoSettings, Threads, read_file, write_ppm};
use jxl::api::{
    Event, JxlColorType, JxlDataFormat, JxlDecoder, JxlDecoderOptions, JxlOutputBuffer,
    JxlPixelFormat,
};
use std::path::Path;

struct Decoder {
    file: Vec<u8>,
}

impl Codec for Decoder {
    type Settings = NoSettings;

    fn prepare(input: &Path, _: NoSettings, _: Threads) -> Result<Self> {
        Ok(Self {
            file: read_file(input)?,
        })
    }

    fn run(&mut self) -> Result<Vec<u8>> {
        // The whole file is in memory, so "need more input" means it is cut off.
        let mut input = self.file.as_slice();

        let mut decoder = JxlDecoder::new(JxlDecoderOptions::default());
        decoder.process(&mut input, None, None)?;
        let info = decoder.basic_info().context("no image header")?;
        let (width, height) = info.size;

        // 8-bit RGB without the extra channels, as jxl-oxide returns it.
        let format = decoder.current_pixel_format().context("no pixel format")?;
        let extra_channels = format.extra_channel_format.len();
        decoder.set_pixel_format(JxlPixelFormat {
            color_type: JxlColorType::Rgb,
            color_data_format: Some(JxlDataFormat::U8 { bit_depth: 8 }),
            extra_channel_format: vec![None; extra_channels],
        })?;

        if let Event::NeedMoreInput { .. } = decoder.process(&mut input, None, None)? {
            bail!("no frame header");
        }

        let row = width * JxlColorType::Rgb.samples_per_pixel();
        let mut rgb = vec![0; row * height];
        let mut buffers = [JxlOutputBuffer::new(&mut rgb, height, row)];
        if let Event::NeedMoreInput { .. } =
            decoder.process(&mut input, Some(&mut buffers), None)?
        {
            bail!("the frame is cut off");
        }
        write_ppm(width as u32, height as u32, &rgb)
    }
}

fn main() -> Result<()> {
    benchmark_harness::main::<Decoder>()
}
