use anyhow::Result;
use benchmark_harness::{Codec, Rgb, Threads, read_ppm};
use imgref::ImgRef;
use rgb::FromSlice;
use std::path::Path;
use zenavif::{
    Av1Backend, EncodeBitDepth, EncodeChromaSubsampling, EncodeColorModel, EncodePixelRange,
    EncoderConfig, StopToken, SvtTune, SvtTuning, Unstoppable,
};

benchmark_harness::settings! {
    quality: f32, "upstream:EncoderConfig::quality", 1.0..=100.0;
    speed: u8, "upstream:EncoderConfig::speed", 1..=10;
    // If not given, zenavif picks by what is asked for, svt first.
    backend: Av1Backend, "upstream:EncoderConfig::backend",
        {"svt" => Av1Backend::Zenav1Svt, "ravif" => Av1Backend::Zenravif};
    // Needs color=rgb with svt.
    lossless: bool, "upstream:EncoderConfig::with_lossless";
    chroma: EncodeChromaSubsampling, "upstream:EncoderConfig::chroma_subsampling",
        {"420" => EncodeChromaSubsampling::Yuv420, "444" => EncodeChromaSubsampling::Yuv444};
    color: EncodeColorModel, "upstream:EncoderConfig::color_model",
        {"ycbcr" => EncodeColorModel::YCbCr, "rgb" => EncodeColorModel::Rgb};
    bit_depth: EncodeBitDepth, "upstream:EncoderConfig::bit_depth",
        {"8" => EncodeBitDepth::Eight, "10" => EncodeBitDepth::Ten};
    range: EncodePixelRange, "upstream:EncoderConfig::pixel_range",
        {"full" => EncodePixelRange::Full, "limited" => EncodePixelRange::Limited};
    // For svt only.
    tune: SvtTune, "upstream:SvtTuning::tune EncoderConfig::with_svt_tuning", {
        "vq" => SvtTune::VisualQuality,
        "psnr" => SvtTune::Psnr,
        "ssim" => SvtTune::Ssim,
        "still-image" => SvtTune::StillImage,
        "ms-ssim" => SvtTune::MsSsim,
    };
    sharpness: i8, "upstream:SvtTuning::sharpness", (-7)..=7;
    // 0 turns it off.
    variance_boost: u8, "upstream:SvtTuning::variance_boost", 0..=4;
    variance_octile: u8, "upstream:SvtTuning::variance_octile", 1..=8;
    quantization_matrices: bool, "upstream:SvtTuning::quantization_matrices";
    ac_bias: f32, "upstream:SvtTuning::ac_bias", 0.0..=8.0;
    screen_content: bool, "upstream:SvtTuning::screen_content";
    // For ravif only.
    qm: bool, "upstream:EncoderConfig::with_qm";
    // 0 turns it off.
    vaq_strength: f32, "upstream:EncoderConfig::with_vaq", 0.0..=4.0;
    still_image_tuning: bool, "upstream:EncoderConfig::with_still_image_tuning";
    seg_boost: f32, "upstream:EncoderConfig::with_seg_boost", 0.5..=4.0;
    cdef: bool, "upstream:EncoderConfig::with_cdef";
    rdo_tx_decision: bool, "upstream:EncoderConfig::with_rdo_tx_decision";
    sgr_full: bool, "upstream:EncoderConfig::with_sgr_full";
    lru_on_skip: bool, "upstream:EncoderConfig::with_lru_on_skip";
    segmentation_complex: bool, "upstream:EncoderConfig::with_segmentation_complex";
    encode_bottomup: bool, "upstream:EncoderConfig::with_encode_bottomup";
    trellis: bool, "upstream:EncoderConfig::with_trellis";
}

struct Encoder {
    photo: Rgb,
    config: EncoderConfig,
}

impl Codec for Encoder {
    type Settings = Settings;

    fn prepare(input: &Path, settings: Settings, threads: Threads) -> Result<Self> {
        let tuning = SvtTuning::new();
        benchmark_harness::apply!(tuning, settings:
            tune => tune,
            sharpness => sharpness,
            variance_octile => variance_octile,
            ac_bias => ac_bias,
        );
        let tuning = match settings.variance_boost {
            Some(strength) => tuning.variance_boost((strength > 0).then_some(strength)),
            None => tuning,
        };
        let tuning = match settings.quantization_matrices {
            // The levels that SVT-AV1 uses when only told to turn them on.
            Some(on) => tuning.quantization_matrices(on.then_some((8, 15))),
            None => tuning,
        };
        let tuning = match settings.screen_content {
            Some(on) => tuning.screen_content(Some(on)),
            None => tuning,
        };
        // 0 is zenavif's word for as many as there are cores.
        let config = EncoderConfig::new()
            .threads(Some(threads.count()).filter(|&count| count > 0))
            .with_svt_tuning(tuning);
        benchmark_harness::apply!(config, settings:
            quality => quality,
            speed => speed,
            backend => backend,
            lossless => with_lossless,
            chroma => chroma_subsampling,
            color => color_model,
            bit_depth => bit_depth,
            range => pixel_range,
            qm => with_qm,
            still_image_tuning => with_still_image_tuning,
        );
        let config = match settings.vaq_strength {
            Some(strength) => config.with_vaq(strength > 0.0, strength.into()),
            None => config,
        };
        let config = match settings.seg_boost {
            Some(boost) => config.with_seg_boost(Some(boost.into())),
            None => config,
        };
        // Not given means that zenavif's speed setting decides.
        let config = config
            .with_cdef(settings.cdef)
            .with_rdo_tx_decision(settings.rdo_tx_decision)
            .with_sgr_full(settings.sgr_full)
            .with_lru_on_skip(settings.lru_on_skip)
            .with_segmentation_complex(settings.segmentation_complex)
            .with_encode_bottomup(settings.encode_bottomup)
            .with_trellis(settings.trellis);
        Ok(Self {
            photo: read_ppm(input)?,
            config,
        })
    }

    fn run(&mut self) -> Result<Vec<u8>> {
        let photo = &self.photo;
        let pixels = ImgRef::new(
            photo.pixels.as_rgb(),
            photo.width as usize,
            photo.height as usize,
        );
        let stop = StopToken::new(Unstoppable);
        Ok(zenavif::encode_rgb8(pixels, &self.config, stop)?.avif_file)
    }
}

fn main() -> Result<()> {
    benchmark_harness::main::<Encoder>()
}
