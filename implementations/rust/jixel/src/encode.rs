use anyhow::Result;
use benchmark_harness::{Codec, Rgb, Threads, read_ppm};
use jixel::{
    Arbiter, CodingTransform, DecodingSpeed, EncodeConfig, Grain, GroupOrder, LossyModular, Speed,
};
use std::path::Path;

benchmark_harness::settings! {
    // 0 is lossless.
    distance: f32, "upstream:EncodeConfig::with_distance EncodeConfig::with_lossless",
        0.0..=25.0;
    // jixel names its speeds. The numbers run like libjxl's, but the steps differ.
    effort: Speed, "upstream:EncodeConfig::with_speed", {
        "1" => Speed::UltraFast,
        "2" => Speed::Fastest,
        "3" => Speed::Fast,
        "4" => Speed::Medium,
        "5" => Speed::MediumSlow,
        "6" => Speed::Slow,
        "7" => Speed::ExtraSlow,
    };
    arbiter: Arbiter, "upstream:EncodeConfig::with_arbiter",
        {"ssimulacra2" => Arbiter::Ssimulacra2, "cvvdp" => Arbiter::Cvvdp};
    decoding_speed: DecodingSpeed, "upstream:EncodeConfig::with_decoding_speed", {
        "fastest" => DecodingSpeed::Fastest,
        "fast" => DecodingSpeed::Fast,
        "slow" => DecodingSpeed::Slow,
    };
    coding_transform: CodingTransform, "upstream:EncodeConfig::with_coding_transform", {
        "xyb" => CodingTransform::Xyb,
        "ycbcr" => CodingTransform::YCbCr,
        "rgb" => CodingTransform::Rgb,
    };
    grain: Grain, "upstream:EncodeConfig::with_grain",
        {"off" => Grain::Off, "auto" => Grain::Auto};
    learned_rate: bool, "upstream:EncodeConfig::with_learned_rate";
    lossy_modular: LossyModular, "upstream:EncodeConfig::with_lossy_modular", {
        "off" => LossyModular::Off,
        "auto" => LossyModular::Auto,
        "force" => LossyModular::Force,
    };
    modular_vertical_first: bool, "upstream:EncodeConfig::with_modular_vertical_first";
    near_lossless: u16, "upstream:EncodeConfig::with_near_lossless", 0..=255;
    progressive: bool, "upstream:EncodeConfig::with_progressive";
    progressive_passes: u32, "upstream:EncodeConfig::progressive_passes", 1..=4;
    progressive_dc: bool, "upstream:EncodeConfig::with_progressive_dc";
    progressive_dc_levels: u32, "upstream:EncodeConfig::with_progressive_dc_levels", 1..=16;
    group_order: GroupOrder, "upstream:EncodeConfig::with_group_order", {
        "scanline" => GroupOrder::Scanline,
        "center-first" => GroupOrder::CenterFirst,
        "diagonals" => GroupOrder::Diagonals,
    };
}

struct Encoder {
    photo: Rgb,
    config: EncodeConfig,
}

impl Codec for Encoder {
    type Settings = Settings;

    fn prepare(input: &Path, settings: Settings, threads: Threads) -> Result<Self> {
        let config = EncodeConfig::default().with_num_threads(threads.count());
        let config = match settings.distance {
            None => config,
            Some(distance) if distance > 0.0 => config.with_distance(distance),
            Some(_) => config.with_lossless(true),
        };
        benchmark_harness::apply!(config, settings:
            effort => with_speed,
            arbiter => with_arbiter,
            decoding_speed => with_decoding_speed,
            coding_transform => with_coding_transform,
            grain => with_grain,
            learned_rate => with_learned_rate,
            lossy_modular => with_lossy_modular,
            modular_vertical_first => with_modular_vertical_first,
            near_lossless => with_near_lossless,
            progressive => with_progressive,
            progressive_dc => with_progressive_dc,
            progressive_dc_levels => with_progressive_dc_levels,
            group_order => with_group_order,
        );
        let mut config = config;
        if settings.progressive_passes.is_some() {
            config.progressive_passes = settings.progressive_passes;
        }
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
        Ok(jixel::encode_image(
            pixels,
            *width as usize,
            *height as usize,
            &self.config,
        )?)
    }
}

fn main() -> Result<()> {
    benchmark_harness::main::<Encoder>()
}
