use anyhow::{Result, bail};
use avif_serialize::{Aviffy, constants as avif};
use benchmark_harness::{Codec, Rgb, Threads, read_ppm};
use rav1e::prelude::*;
use std::path::Path;

benchmark_harness::settings! {
    // rav1e counts from 0 (best) to 255. Here 0 is the worst and 100 the best.
    quality: u32, "upstream:EncoderConfig::quantizer", 0..=100;
    speed: u8, "upstream:EncoderConfig::speed_settings SpeedSettings::from_preset", 0..=10;
    tune: Tune, "upstream:EncoderConfig::tune",
        {"psnr" => Tune::Psnr, "psychovisual" => Tune::Psychovisual};
    chroma: ChromaSampling, "upstream:EncoderConfig::chroma_sampling",
        {"420" => ChromaSampling::Cs420, "444" => ChromaSampling::Cs444};
    depth: u8, "upstream:EncoderConfig::bit_depth", {"8" => 8, "10" => 10};
    still_picture: bool, "upstream:EncoderConfig::still_picture";
    low_latency: bool, "upstream:EncoderConfig::low_latency";
    tiles: usize, "upstream:EncoderConfig::tiles", 1..=4096;
}

struct Encoder {
    photo: Rgb,
    config: EncoderConfig,
}

impl Codec for Encoder {
    type Settings = Settings;

    fn prepare(input: &Path, settings: Settings, _: Threads) -> Result<Self> {
        let photo = read_ppm(input)?;
        let mut config = EncoderConfig {
            width: photo.width as usize,
            height: photo.height as usize,
            // What `fill` below writes.
            pixel_range: PixelRange::Full,
            color_description: Some(ColorDescription {
                color_primaries: ColorPrimaries::BT709,
                transfer_characteristics: TransferCharacteristics::SRGB,
                matrix_coefficients: MatrixCoefficients::BT709,
            }),
            ..Default::default()
        };
        if let Some(quality) = settings.quality {
            config.quantizer = ((100 - quality) * 255 / 100) as usize;
        }
        if let Some(speed) = settings.speed {
            config.speed_settings = SpeedSettings::from_preset(speed);
        }
        benchmark_harness::assign!(config, settings:
            tune,
            chroma => chroma_sampling,
            depth => bit_depth,
            still_picture,
            low_latency,
            tiles,
        );
        Ok(Self { photo, config })
    }

    fn run(&mut self) -> Result<Vec<u8>> {
        let av1 = if self.config.bit_depth == 8 {
            encode::<u8>(&self.photo, &self.config)?
        } else {
            encode::<u16>(&self.photo, &self.config)?
        };
        let half = self.config.chroma_sampling == ChromaSampling::Cs420;
        Ok(Aviffy::new()
            .set_matrix_coefficients(avif::MatrixCoefficients::Bt709)
            .set_color_primaries(avif::ColorPrimaries::Bt709)
            .set_transfer_characteristics(avif::TransferCharacteristics::Srgb)
            .set_full_color_range(true)
            .set_chroma_subsampling((half, half))
            .to_vec(
                &av1,
                None,
                self.photo.width,
                self.photo.height,
                self.config.bit_depth as u8,
            ))
    }
}

fn encode<T: Pixel>(photo: &Rgb, config: &EncoderConfig) -> Result<Vec<u8>> {
    let mut context = Config::new()
        .with_encoder_config(config.clone())
        .new_context::<T>()?;
    let mut frame = context.new_frame();
    fill(&mut frame, photo, config);
    context.send_frame(frame)?;
    context.flush();

    let mut output = Vec::new();
    loop {
        match context.receive_packet() {
            Ok(packet) => output.extend_from_slice(&packet.data),
            Err(EncoderStatus::Encoded) => {}
            Err(EncoderStatus::LimitReached) => return Ok(output),
            Err(error) => bail!("{error:?}"),
        }
    }
}

/// rav1e takes YCbCr only. 4:2:0 chroma is the average of its four pixels.
fn fill<T: Pixel>(frame: &mut Frame<T>, photo: &Rgb, config: &EncoderConfig) {
    let (width, height) = (config.width, config.height);
    let half = config.chroma_sampling == ChromaSampling::Cs420;
    let depth = config.bit_depth;
    for (channel, plane) in frame.planes.iter_mut().enumerate() {
        let step = if channel > 0 && half { 2 } else { 1 };
        let stride = plane.cfg.stride;
        let rows = plane.data_origin_mut().chunks_mut(stride);
        for (y, row) in (0..height).step_by(step).zip(rows) {
            for (x, sample) in (0..width).step_by(step).zip(row) {
                let mut rgb = [0.0; 3];
                for dy in 0..step {
                    for dx in 0..step {
                        let (y, x) = ((y + dy).min(height - 1), (x + dx).min(width - 1));
                        let pixel = &photo.pixels[(y * width + x) * 3..][..3];
                        for (sum, &value) in rgb.iter_mut().zip(pixel) {
                            *sum += f32::from(value);
                        }
                    }
                }
                let rgb = rgb.map(|sum| sum / (step * step) as f32);
                *sample = T::cast_from(code(ycbcr(rgb, depth)[channel], depth));
            }
        }
    }
}

/// Full-range BT.709.
fn ycbcr([r, g, b]: [f32; 3], depth: usize) -> [f32; 3] {
    let scale = ((1 << depth) - 1) as f32 / 255.0;
    let grey = (1 << (depth - 1)) as f32;
    let y = 0.2126 * r + 0.7152 * g + 0.0722 * b;
    [
        y * scale,
        (b - y) / 1.8556 * scale + grey,
        (r - y) / 1.5748 * scale + grey,
    ]
}

/// The nearest code. `as` alone rounds down, which darkens and tints the photo.
fn code(value: f32, depth: usize) -> u16 {
    value.round().clamp(0.0, ((1 << depth) - 1) as f32) as u16
}

fn main() -> Result<()> {
    benchmark_harness::main::<Encoder>()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn grey_stays_exact_and_neutral() {
        for level in 0..=255 {
            let codes = ycbcr([level as f32; 3], 8).map(|v| code(v, 8));
            assert_eq!(codes, [level, 128, 128]);
        }
        assert_eq!(ycbcr([255.0; 3], 10).map(|v| code(v, 10)), [1023, 512, 512]);
    }

    #[test]
    fn conversion_is_unbiased() {
        let (mut error, mut count) = (0.0, 0.0);
        for r in (0..256).step_by(5) {
            for g in (0..256).step_by(5) {
                for b in (0..256).step_by(5) {
                    for value in ycbcr([r as f32, g as f32, b as f32], 8) {
                        error += f32::from(code(value, 8)) - value;
                        count += 1.0;
                    }
                }
            }
        }
        // Rounding down gives about -0.5 here.
        assert!((error / count).abs() < 0.02, "bias {}", error / count);
    }
}
