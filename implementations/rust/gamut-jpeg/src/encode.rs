use anyhow::Result;
use benchmark_harness::{Codec, Rgb, Threads, read_ppm};
use gamut_core::{Dimensions, EncodeImage, ImageRef, Rgb8};
use gamut_jpeg::{
    ChromaSubsampling, JpegColorMode, JpegEncoder, JpegliConfig, Process, ProgressiveScript,
    RdOptimization, jpegli_quality_to_distance,
};
use std::path::Path;

benchmark_harness::settings! {
    quality: u8, "upstream:JpegEncoder::with_quality", 1..=100;
    // jpegli's quantization instead of libjpeg's. The next two belong to it.
    jpegli: bool, "upstream:JpegEncoder::with_jpegli";
    adaptive_quantization: bool, "upstream:JpegliConfig::with_adaptive_quantization";
    standard_tables: bool, "upstream:JpegliConfig::with_standard_tables";
    trellis: RdOptimization, "upstream:JpegEncoder::with_rd_optimization", {
        "none" => RdOptimization::None,
        "trellis" => RdOptimization::Trellis,
        "adaptive" => RdOptimization::TrellisAdaptive,
    };
    process: Process, "upstream:JpegEncoder::with_process", {
        "baseline" => Process::Baseline,
        "optimized" => Process::Optimized,
        "progressive-libjpeg" => Process::Progressive(ProgressiveScript::Libjpeg),
        "progressive-mozjpeg" => Process::Progressive(ProgressiveScript::Mozjpeg),
    };
    subsampling: ChromaSubsampling, "upstream:JpegEncoder::with_subsampling", {
        "420" => ChromaSubsampling::Cs420,
        "422" => ChromaSubsampling::Cs422,
        "440" => ChromaSubsampling::Cs440,
        "444" => ChromaSubsampling::Cs444,
    };
    color: JpegColorMode, "upstream:JpegEncoder::with_color_mode",
        {"ycbcr" => JpegColorMode::Ycbcr, "xyb" => JpegColorMode::Xyb};
}

struct Encoder {
    photo: Rgb,
    encoder: JpegEncoder,
}

impl Codec for Encoder {
    type Settings = Settings;

    fn prepare(input: &Path, settings: Settings, _: Threads) -> Result<Self> {
        let encoder = JpegEncoder::new();
        let encoder = if settings.jpegli == Some(true) {
            let distance = jpegli_quality_to_distance(settings.quality.unwrap_or(75));
            let jpegli = JpegliConfig::new(distance)?;
            benchmark_harness::apply!(jpegli, settings:
                adaptive_quantization => with_adaptive_quantization,
                standard_tables => with_standard_tables,
            );
            encoder.with_jpegli(jpegli)
        } else {
            anyhow::ensure!(
                settings.adaptive_quantization.is_none() && settings.standard_tables.is_none(),
                "adaptive_quantization and standard_tables need jpegli=true"
            );
            benchmark_harness::apply!(encoder, settings: quality => with_quality);
            encoder
        };
        benchmark_harness::apply!(encoder, settings:
            trellis => with_rd_optimization,
            process => with_process,
            subsampling => with_subsampling,
            color => with_color_mode,
        );
        Ok(Self {
            photo: read_ppm(input)?,
            encoder,
        })
    }

    fn run(&mut self) -> Result<Vec<u8>> {
        let size = Dimensions::new(self.photo.width, self.photo.height)?;
        let image = ImageRef::<Rgb8>::new(&self.photo.pixels, size)?;
        Ok(self.encoder.encode_to_vec(image)?)
    }
}

fn main() -> Result<()> {
    benchmark_harness::main::<Encoder>()
}
