use anyhow::{Context, Result};
use benchmark_harness::{Codec, Threads, read_ppm};
use jpeg_encoder::{ChromaSubsamplingMethod, ColorType, QuantizationTableType, SamplingFactor};
use std::path::Path;

benchmark_harness::settings! {
    quality: u8, "upstream:Encoder::new Encoder::set_quality", 1..=100;
    progressive: bool, "upstream:Encoder::set_progressive";
    progressive_scans: u8, "upstream:Encoder::set_progressive_scans", 2..=64;
    optimize_coding: bool, "upstream:Encoder::set_optimized_huffman_tables";
    subsampling: SamplingFactor, "upstream:Encoder::set_sampling_factor", {
        "420" => SamplingFactor::R_4_2_0,
        "422" => SamplingFactor::R_4_2_2,
        "440" => SamplingFactor::R_4_4_0,
        "444" => SamplingFactor::R_4_4_4,
    };
    subsampling_method: ChromaSubsamplingMethod,
        "upstream:Encoder::set_chroma_subsampling_method", {
        "nearest" => ChromaSubsamplingMethod::Nearest,
        "average" => ChromaSubsamplingMethod::Average,
    };
    quant_table: QuantizationTableType, "upstream:Encoder::set_quantization_tables", {
        "default" => QuantizationTableType::Default,
        "flat" => QuantizationTableType::Flat,
        "ms-ssim" => QuantizationTableType::CustomMsSsim,
        "psnr-hvs" => QuantizationTableType::CustomPsnrHvs,
        "imagemagick" => QuantizationTableType::ImageMagick,
        "klein" => QuantizationTableType::KleinSilversteinCarney,
        "dental" => QuantizationTableType::DentalXRays,
        "visual-detection" => QuantizationTableType::VisualDetectionModel,
        "improved-detection" => QuantizationTableType::ImprovedDetectionModel,
    };
}

struct Encoder {
    pixels: Vec<u8>,
    width: u16,
    height: u16,
    settings: Settings,
}

impl Codec for Encoder {
    type Settings = Settings;

    fn prepare(input: &Path, settings: Settings, _: Threads) -> Result<Self> {
        let photo = read_ppm(input)?;
        settings
            .quality
            .context("give quality, it has no default")?;
        Ok(Self {
            width: photo.width.try_into().context("too wide for a JPEG")?,
            height: photo.height.try_into().context("too high for a JPEG")?,
            pixels: photo.pixels,
            settings,
        })
    }

    fn run(&mut self) -> Result<Vec<u8>> {
        let settings = &self.settings;
        let mut output = Vec::new();
        let quality = settings.quality.context("no quality")?;
        let mut encoder = jpeg_encoder::Encoder::new(&mut output, quality);
        if let Some(progressive) = settings.progressive {
            encoder.set_progressive(progressive);
        }
        if let Some(scans) = settings.progressive_scans {
            encoder.set_progressive_scans(scans);
        }
        if let Some(optimize) = settings.optimize_coding {
            encoder.set_optimized_huffman_tables(optimize);
        }
        if let Some(subsampling) = settings.subsampling {
            encoder.set_sampling_factor(subsampling);
        }
        if let Some(method) = settings.subsampling_method {
            encoder.set_chroma_subsampling_method(method);
        }
        if let Some(table) = &settings.quant_table {
            encoder.set_quantization_tables(table.clone(), table.clone());
        }
        encoder.encode(&self.pixels, self.width, self.height, ColorType::Rgb)?;
        Ok(output)
    }
}

fn main() -> Result<()> {
    benchmark_harness::main::<Encoder>()
}
