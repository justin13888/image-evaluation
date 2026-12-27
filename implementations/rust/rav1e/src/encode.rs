use anyhow::{Context, Result};
use benchmark_harness::{Args, BenchmarkImplementation};
use rav1e::prelude::*;

struct Rav1eBench;

struct BenchContext {
    width: usize,
    height: usize,
    rgb_data: Vec<u8>,
    quantizer: usize,
    speed: u8,
    chroma_sampling: ChromaSampling,
}

/// Full-range BT.709 YCbCr. Chroma is centred on 128.
fn ycbcr(r: f32, g: f32, b: f32) -> [f32; 3] {
    let y = 0.2126 * r + 0.7152 * g + 0.0722 * b;
    [y, (b - y) / 1.8556 + 128.0, (r - y) / 1.5748 + 128.0]
}

/// Nearest 8-bit code. A bare `as u8` truncates, which darkens and tints the
/// whole image by half a level before the encoder sees it.
fn code(value: f32) -> u8 {
    value.round().clamp(0.0, 255.0) as u8
}

impl BenchmarkImplementation for Rav1eBench {
    fn name(&self) -> &'static str {
        "rav1e-encode"
    }

    fn prepare(&self, args: &Args) -> Result<Box<dyn std::any::Any>> {
        // Load the raw image data (PPM format expected)
        let (width, height, rgb_data) = benchmark_harness::decode_ppm_rgb8(&args.input)?;

        // Map AVIF quality (0-100) to rav1e quantizer (0=lossless, 255=worst):
        // quantizer ≈ (100 - quality) * 255 / 100. e.g. Q65 → 89, Q85 → 38.
        // TODO: enable film grain synthesis (rav1e EncoderConfig::film_grain_params);
        // currently omitted as it requires calibrated noise parameters.
        let quality = args.param_u32("quality", 65).min(100);
        let quantizer = ((100 - quality) * 255 / 100) as usize;
        let speed = args.param_u32("speed", 6) as u8;
        let chroma_sampling = if args.param_str("chroma", "420") == "444" {
            ChromaSampling::Cs444
        } else {
            ChromaSampling::Cs420
        };

        Ok(Box::new(BenchContext {
            width: width as usize,
            height: height as usize,
            rgb_data,
            quantizer,
            speed,
            chroma_sampling,
        }))
    }

    fn run(&self, _args: &Args, context: &mut dyn std::any::Any) -> Result<Vec<u8>> {
        let ctx = context
            .downcast_ref::<BenchContext>()
            .expect("Invalid context");

        // Configure encoder
        let mut enc_config = EncoderConfig {
            width: ctx.width,
            height: ctx.height,
            time_base: Rational::new(1, 30),
            bit_depth: 8,
            chroma_sampling: ctx.chroma_sampling,
            ..Default::default()
        };

        enc_config.quantizer = ctx.quantizer;
        enc_config.speed_settings = SpeedSettings::from_preset(ctx.speed);

        // Tag the AV1 bitstream to match the manual full-range BT.709 RGB->YUV
        // conversion below. rav1e defaults to Limited range + unspecified matrix
        // coefficients, which would make decoders mis-reconstruct the colors.
        enc_config.pixel_range = PixelRange::Full;
        enc_config.color_description = Some(ColorDescription {
            color_primaries: ColorPrimaries::BT709,
            transfer_characteristics: TransferCharacteristics::SRGB,
            matrix_coefficients: MatrixCoefficients::BT709,
        });

        let cfg = Config::new().with_encoder_config(enc_config);

        let mut enc_ctx = cfg
            .new_context::<u8>()
            .context("Failed to create encoder context")?;

        // Create frame and convert RGB to YUV
        let mut frame = enc_ctx.new_frame();

        // Cache strides to avoid borrow conflicts
        let y_stride = frame.planes[0].cfg.stride;

        // Fill Y plane (BT.709 luma)
        for y in 0..ctx.height {
            for x in 0..ctx.width {
                let idx = (y * ctx.width + x) * 3;
                let r = ctx.rgb_data[idx] as f32;
                let g = ctx.rgb_data[idx + 1] as f32;
                let b = ctx.rgb_data[idx + 2] as f32;
                frame.planes[0].data_origin_mut()[y * y_stride + x] = code(ycbcr(r, g, b)[0]);
            }
        }

        let u_stride = frame.planes[1].cfg.stride;
        let v_stride = frame.planes[2].cfg.stride;

        match ctx.chroma_sampling {
            ChromaSampling::Cs420 => {
                // Average 2x2 blocks for chroma downsampling
                for y in (0..ctx.height).step_by(2) {
                    for x in (0..ctx.width).step_by(2) {
                        let mut r_sum = 0.0f32;
                        let mut g_sum = 0.0f32;
                        let mut b_sum = 0.0f32;
                        let mut count = 0u32;
                        for dy in 0..2usize {
                            for dx in 0..2usize {
                                let py = (y + dy).min(ctx.height - 1);
                                let px = (x + dx).min(ctx.width - 1);
                                let idx = (py * ctx.width + px) * 3;
                                r_sum += ctx.rgb_data[idx] as f32;
                                g_sum += ctx.rgb_data[idx + 1] as f32;
                                b_sum += ctx.rgb_data[idx + 2] as f32;
                                count += 1;
                            }
                        }
                        let r = r_sum / count as f32;
                        let g = g_sum / count as f32;
                        let b = b_sum / count as f32;
                        let [_, u, v] = ycbcr(r, g, b);
                        let (u_val, v_val) = (code(u), code(v));
                        let uv_y = y / 2;
                        let uv_x = x / 2;
                        frame.planes[1].data_origin_mut()[uv_y * u_stride + uv_x] = u_val;
                        frame.planes[2].data_origin_mut()[uv_y * v_stride + uv_x] = v_val;
                    }
                }
            }
            ChromaSampling::Cs444 => {
                // Full chroma resolution — one U/V per pixel
                for y in 0..ctx.height {
                    for x in 0..ctx.width {
                        let idx = (y * ctx.width + x) * 3;
                        let r = ctx.rgb_data[idx] as f32;
                        let g = ctx.rgb_data[idx + 1] as f32;
                        let b = ctx.rgb_data[idx + 2] as f32;
                        let [_, u, v] = ycbcr(r, g, b);
                        let (u_val, v_val) = (code(u), code(v));
                        frame.planes[1].data_origin_mut()[y * u_stride + x] = u_val;
                        frame.planes[2].data_origin_mut()[y * v_stride + x] = v_val;
                    }
                }
            }
            _ => unreachable!("Unsupported chroma sampling"),
        }

        enc_ctx.send_frame(frame).context("Failed to send frame")?;
        enc_ctx.flush();

        let mut encoded_data = Vec::new();
        loop {
            match enc_ctx.receive_packet() {
                Ok(pkt) => {
                    encoded_data.extend_from_slice(&pkt.data);
                }
                Err(EncoderStatus::Encoded) | Err(EncoderStatus::LimitReached) => break,
                Err(e) => anyhow::bail!("Encoding error: {e:?}"),
            }
        }

        // Wrap the raw AV1 bitstream into an AVIF (ISOBMFF) container. The colr
        // box must match the bitstream's color description (full-range BT.709)
        // and the actual chroma subsampling, otherwise the reference decoder
        // reconstructs the wrong pixels. `serialize_to_vec` would emit no colr
        // box at all and mislabel chroma as 4:4:4, so build the muxer explicitly.
        // Note: these constants are avif_serialize's own enums (variants `Bt709`,
        // `Srgb`), distinct from the rav1e enums in scope above.
        let mut aviffy = avif_serialize::Aviffy::new();
        aviffy
            .set_matrix_coefficients(avif_serialize::constants::MatrixCoefficients::Bt709)
            .set_color_primaries(avif_serialize::constants::ColorPrimaries::Bt709)
            .set_transfer_characteristics(avif_serialize::constants::TransferCharacteristics::Srgb)
            .set_full_color_range(true)
            .set_chroma_subsampling(match ctx.chroma_sampling {
                ChromaSampling::Cs420 => (true, true),
                _ => (false, false),
            });
        let output = aviffy.to_vec(&encoded_data, None, ctx.width as u32, ctx.height as u32, 8);

        Ok(output)
    }
}

fn main() -> Result<()> {
    benchmark_harness::main(Rav1eBench)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn grey_stays_exact_and_neutral() {
        for level in 0..=255u8 {
            let v = f32::from(level);
            assert_eq!(ycbcr(v, v, v).map(code), [level, 128, 128]);
        }
    }

    #[test]
    fn conversion_is_unbiased() {
        let (mut error, mut count) = (0.0, 0.0);
        for r in (0..256).step_by(5) {
            for g in (0..256).step_by(5) {
                for b in (0..256).step_by(5) {
                    for plane in ycbcr(r as f32, g as f32, b as f32) {
                        error += f32::from(code(plane)) - plane;
                        count += 1.0;
                    }
                }
            }
        }
        // Truncation gives about -0.5 here.
        assert!((error / count).abs() < 0.02, "bias {}", error / count);
    }
}
