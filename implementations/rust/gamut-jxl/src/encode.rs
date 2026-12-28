use anyhow::{Context, Result};
use benchmark_harness::{Codec, Rgb, Threads, read_ppm};
use gamut_core::{Dimensions, EncodeImage, ImageRef, Rgb8};
use gamut_jxl::{
    DecodingSpeed, Distance, EdgePreservingFilter, Effort, FrameSettings, GroupOrder, JxlEncoder,
    ModularGroupSize, ModularMode, ModularPredictor, ProgressiveDc, Resampling, Toggle,
};
use std::path::Path;

// The names and numbers are libjxl's, which this encoder calls.
benchmark_harness::settings! {
    // 0 is lossless.
    distance: f32, "upstream:JxlEncoder::lossy", 0.0..=25.0;
    effort: u8, "upstream:JxlEncoder::with_effort", 1..=10;
    modular: ModularMode, "upstream:JxlEncoder::with_modular", {
        "-1" => ModularMode::Auto,
        "0" => ModularMode::VarDct,
        "1" => ModularMode::Modular,
    };
    decoding_speed: DecodingSpeed, "upstream:FrameSettings::with_decoding_speed", {
        "0" => DecodingSpeed::Tier0,
        "1" => DecodingSpeed::Tier1,
        "2" => DecodingSpeed::Tier2,
        "3" => DecodingSpeed::Tier3,
        "4" => DecodingSpeed::Tier4,
    };
    resampling: Resampling, "upstream:FrameSettings::with_resampling", {
        "1" => Resampling::Off,
        "2" => Resampling::By2,
        "4" => Resampling::By4,
        "8" => Resampling::By8,
    };
    photon_noise: u32, "upstream:FrameSettings::with_photon_noise_iso", 0..=102_400;
    noise: Toggle, "upstream:FrameSettings::with_adaptive_noise",
        {"0" => Toggle::Off, "1" => Toggle::On};
    dots: Toggle, "upstream:FrameSettings::with_dots", {"0" => Toggle::Off, "1" => Toggle::On};
    patches: Toggle, "upstream:FrameSettings::with_patches",
        {"0" => Toggle::Off, "1" => Toggle::On};
    epf: EdgePreservingFilter, "upstream:FrameSettings::with_edge_preserving_filter", {
        "0" => EdgePreservingFilter::Off,
        "1" => EdgePreservingFilter::Level1,
        "2" => EdgePreservingFilter::Level2,
        "3" => EdgePreservingFilter::Level3,
    };
    gaborish: Toggle, "upstream:FrameSettings::with_gaborish",
        {"0" => Toggle::Off, "1" => Toggle::On};
    group_order: GroupOrder, "upstream:FrameSettings::with_group_order",
        {"0" => GroupOrder::Scanline, "1" => GroupOrder::CenterFirst};
    responsive: Toggle, "upstream:FrameSettings::with_responsive",
        {"0" => Toggle::Off, "1" => Toggle::On};
    progressive_ac: Toggle, "upstream:FrameSettings::with_progressive_ac",
        {"0" => Toggle::Off, "1" => Toggle::On};
    qprogressive_ac: Toggle, "upstream:FrameSettings::with_qprogressive_ac",
        {"0" => Toggle::Off, "1" => Toggle::On};
    progressive_dc: ProgressiveDc, "upstream:FrameSettings::with_progressive_dc", {
        "0" => ProgressiveDc::Off,
        "1" => ProgressiveDc::OneLevel,
        "2" => ProgressiveDc::TwoLevels,
    };
    modular_color_space: u8, "upstream:FrameSettings::with_modular_color_space", 0..=41;
    modular_group_size: ModularGroupSize, "upstream:FrameSettings::with_modular_group_size", {
        "0" => ModularGroupSize::Size128,
        "1" => ModularGroupSize::Size256,
        "2" => ModularGroupSize::Size512,
        "3" => ModularGroupSize::Size1024,
    };
    modular_predictor: ModularPredictor, "upstream:FrameSettings::with_modular_predictor", {
        "0" => ModularPredictor::Zero,
        "1" => ModularPredictor::Left,
        "2" => ModularPredictor::Top,
        "3" => ModularPredictor::Average0,
        "4" => ModularPredictor::Select,
        "5" => ModularPredictor::Gradient,
        "6" => ModularPredictor::Weighted,
        "7" => ModularPredictor::TopRight,
        "8" => ModularPredictor::TopLeft,
        "9" => ModularPredictor::LeftLeft,
        "10" => ModularPredictor::Average1,
        "11" => ModularPredictor::Average2,
        "12" => ModularPredictor::Average3,
        "13" => ModularPredictor::Average4,
        "14" => ModularPredictor::Best,
        "15" => ModularPredictor::Variable,
    };
    modular_ma_tree_learning_percent: f32,
        "upstream:FrameSettings::with_modular_ma_tree_learning_percent", 0.0..=100.0;
    modular_nb_prev_channels: u8, "upstream:FrameSettings::with_modular_nb_prev_channels", 0..=11;
}

struct Encoder {
    photo: Rgb,
    encoder: JxlEncoder,
}

impl Codec for Encoder {
    type Settings = Settings;

    fn prepare(input: &Path, settings: Settings, _: Threads) -> Result<Self> {
        let encoder = match settings.distance {
            Some(distance) if distance > 0.0 => JxlEncoder::lossy(Distance::new(distance)?),
            _ => JxlEncoder::lossless(),
        };
        let encoder = match settings.effort {
            Some(level) => {
                encoder.with_effort(Effort::from_level(level).context("no such effort")?)
            }
            None => encoder,
        };
        let frame = FrameSettings::default();
        benchmark_harness::apply!(frame, settings:
            decoding_speed => with_decoding_speed,
            resampling => with_resampling,
            photon_noise => with_photon_noise_iso,
            noise => with_adaptive_noise,
            dots => with_dots,
            patches => with_patches,
            epf => with_edge_preserving_filter,
            gaborish => with_gaborish,
            group_order => with_group_order,
            responsive => with_responsive,
            progressive_ac => with_progressive_ac,
            qprogressive_ac => with_qprogressive_ac,
            progressive_dc => with_progressive_dc,
            modular_color_space => with_modular_color_space,
            modular_group_size => with_modular_group_size,
            modular_predictor => with_modular_predictor,
            modular_ma_tree_learning_percent => with_modular_ma_tree_learning_percent,
            modular_nb_prev_channels => with_modular_nb_prev_channels,
        );
        benchmark_harness::apply!(encoder, settings: modular => with_modular);
        Ok(Self {
            photo: read_ppm(input)?,
            encoder: encoder.with_frame_settings(frame),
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
