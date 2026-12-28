use anyhow::{Result, bail};
use benchmark_harness::{Codec, Rgb, Threads, read_ppm};
use std::path::Path;
use zenjpeg::encoder::{
    ChromaSubsampling, DownsamplingMethod, EncoderConfig, HuffmanStrategy, OptimizationPreset,
    PixelLayout, ProgressiveScanMode, QuantTableSource, XybSubsampling,
};

#[derive(Clone, Copy)]
enum Color {
    YCbCr,
    Rgb,
    Xyb(XybSubsampling),
}

benchmark_harness::settings! {
    quality: f32, "upstream:EncoderConfig::ycbcr EncoderConfig::quality", 0.0..=100.0;
    color: Color, "upstream:EncoderConfig::ycbcr EncoderConfig::rgb EncoderConfig::xyb", {
        "ycbcr" => Color::YCbCr,
        "rgb" => Color::Rgb,
        "xyb" => Color::Xyb(XybSubsampling::Full),
        "xyb-b-quarter" => Color::Xyb(XybSubsampling::BQuarter),
    };
    subsampling: ChromaSubsampling, "upstream:EncoderConfig::ycbcr", {
        "420" => ChromaSubsampling::Quarter,
        "422" => ChromaSubsampling::HalfHorizontal,
        "440" => ChromaSubsampling::HalfVertical,
        "444" => ChromaSubsampling::None,
    };
    // Sets the tables, scans and trellis. Settings below that are given too win.
    optimization: OptimizationPreset, "upstream:EncoderConfig::optimization", {
        "zen-baseline" => OptimizationPreset::ZenBaseline,
        "zen-progressive" => OptimizationPreset::ZenProgressive,
        "jpegli-baseline" => OptimizationPreset::JpegliBaseline,
        "jpegli-progressive" => OptimizationPreset::JpegliProgressive,
        "mozjpeg-baseline" => OptimizationPreset::MozjpegBaseline,
        "mozjpeg-progressive" => OptimizationPreset::MozjpegProgressive,
        "mozjpeg-max" => OptimizationPreset::MozjpegMaxCompression,
        "hybrid-baseline" => OptimizationPreset::HybridBaseline,
        "hybrid-progressive" => OptimizationPreset::HybridProgressive,
        "hybrid-max" => OptimizationPreset::HybridMaxCompression,
    };
    scans: ProgressiveScanMode, "upstream:EncoderConfig::progressive", {
        "baseline" => ProgressiveScanMode::Baseline,
        "progressive" => ProgressiveScanMode::Progressive,
        "progressive-mozjpeg" => ProgressiveScanMode::ProgressiveMozjpeg,
        "progressive-search" => ProgressiveScanMode::ProgressiveSearch,
        "smallest" => ProgressiveScanMode::Smallest,
        "smallest-search" => ProgressiveScanMode::SmallestSearch,
    };
    huffman: HuffmanStrategy, "upstream:EncoderConfig::huffman", {
        "optimize" => HuffmanStrategy::Optimize,
        "fixed" => HuffmanStrategy::Fixed,
        "fixed-annex-k" => HuffmanStrategy::FixedAnnexK,
    };
    quant_source: QuantTableSource, "upstream:EncoderConfig::quant_source", {
        "jpegli" => QuantTableSource::Jpegli,
        "mozjpeg" => QuantTableSource::MozjpegDefault,
    };
    separate_chroma_tables: bool, "upstream:EncoderConfig::separate_chroma_tables";
    auto_optimize: bool, "upstream:EncoderConfig::auto_optimize";
    adaptive_quantization: bool, "upstream:EncoderConfig::aq_enabled";
    allow_16bit_quant_tables: bool, "upstream:EncoderConfig::allow_16bit_quant_tables";
    deringing: bool, "upstream:EncoderConfig::deringing";
    downsampling: DownsamplingMethod, "upstream:EncoderConfig::downsampling_method", {
        "box" => DownsamplingMethod::Box,
        "gamma-aware" => DownsamplingMethod::GammaAware,
        "sharp" => DownsamplingMethod::GammaAwareIterative,
    };
    pre_blur: f32, "upstream:EncoderConfig::pre_blur", 0.0..=10.0;
}

struct Encoder {
    photo: Rgb,
    config: EncoderConfig,
}

impl Codec for Encoder {
    type Settings = Settings;

    fn prepare(input: &Path, settings: Settings, _: Threads) -> Result<Self> {
        let Some(quality) = settings.quality else {
            bail!("give quality, it has no default");
        };
        let config = match (settings.color, settings.subsampling) {
            (None | Some(Color::YCbCr), Some(subsampling)) => {
                EncoderConfig::ycbcr(quality, subsampling)
            }
            (Some(Color::Rgb), None) => EncoderConfig::rgb(quality),
            (Some(Color::Xyb(subsampling)), None) => EncoderConfig::xyb(quality, subsampling),
            _ => bail!("subsampling belongs to ycbcr, which needs it"),
        };
        benchmark_harness::apply!(config, settings:
            optimization => optimization,
            scans => progressive,
            huffman => huffman,
            quant_source => quant_source,
            separate_chroma_tables => separate_chroma_tables,
            auto_optimize => auto_optimize,
            adaptive_quantization => aq_enabled,
            allow_16bit_quant_tables => allow_16bit_quant_tables,
            deringing => deringing,
            downsampling => downsampling_method,
            pre_blur => pre_blur,
        );
        Ok(Self {
            photo: read_ppm(input)?,
            config,
        })
    }

    fn run(&mut self) -> Result<Vec<u8>> {
        let Rgb {
            width,
            height,
            pixels,
        } = &self.photo;
        Ok(self
            .config
            .encode_bytes(pixels, *width, *height, PixelLayout::Rgb8Srgb)?)
    }
}

fn main() -> Result<()> {
    benchmark_harness::main::<Encoder>()
}
