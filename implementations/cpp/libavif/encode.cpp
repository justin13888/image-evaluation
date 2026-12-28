#include "avif_encode.hpp"

struct Settings : AvifEncoderSettings {
  static SettingList<Settings> list() {
    auto s = AvifEncoderSettings::common<Settings>();
    s.choice("yuv", "upstream:avifPixelFormat", &Settings::yuv,
             {{"420", AVIF_PIXEL_FORMAT_YUV420},
              {"422", AVIF_PIXEL_FORMAT_YUV422},
              {"444", AVIF_PIXEL_FORMAT_YUV444}});
    s.choice("depth", "upstream:avifImage::depth", &Settings::depth,
             {{"8", 8}, {"10", 10}, {"12", 12}});
    // For lossless files, which need yuv=444 and one that does not round.
    s.choice("matrix", "upstream:avifImage::matrixCoefficients",
             &Settings::matrix,
             {{"bt601", AVIF_MATRIX_COEFFICIENTS_BT601},
              {"bt709", AVIF_MATRIX_COEFFICIENTS_BT709},
              {"identity", AVIF_MATRIX_COEFFICIENTS_IDENTITY}});

    // libaom's own settings, under its names. libavif passes them on as text.
    const auto word =
        [&s](const char *name, const char *upstream, const char *key,
             std::vector<std::pair<std::string, const char *>> values) {
          s.choice_with<const char *>(
              name, upstream, std::move(values),
              [key](Settings &settings, const char *value) {
                settings.codec_options[key] = value;
              });
        };
    const auto flag = [&word](const char *name, const char *upstream,
                              const char *key) {
      word(name, upstream, key, {{"true", "1"}, {"false", "0"}});
    };
    word("tune", "upstream:AOME_SET_TUNING", "tune",
         {{"iq", "iq"},
          {"ssim", "ssim"},
          {"ssimulacra2", "ssimulacra2"},
          {"psnr", "psnr"}});
    word("tune_content", "upstream:AV1E_SET_TUNE_CONTENT", "tune-content",
         {{"default", "default"}, {"screen", "screen"}, {"film", "film"}});
    codec_number(s, "sharpness", "upstream:AOME_SET_SHARPNESS", "sharpness", 0,
                 7);
    flag("enable_adaptive_sharpness",
         "upstream:AV1E_SET_ENABLE_ADAPTIVE_SHARPNESS",
         "enable-adaptive-sharpness");
    codec_number(s, "aq_mode", "upstream:AV1E_SET_AQ_MODE", "aq-mode", 0, 3);
    codec_number(s, "deltaq_mode", "upstream:AV1E_SET_DELTAQ_MODE",
                 "deltaq-mode", 0, 6);
    codec_number(s, "deltaq_strength", "upstream:AV1E_SET_DELTAQ_STRENGTH",
                 "deltaq-strength", 0, 1000);
    flag("enable_chroma_deltaq", "upstream:AV1E_SET_ENABLE_CHROMA_DELTAQ",
         "enable-chroma-deltaq");
    flag("enable_qm", "upstream:AV1E_SET_ENABLE_QM", "enable-qm");
    codec_number(s, "qm_min", "upstream:AV1E_SET_QM_MIN", "qm-min", 0, 15);
    codec_number(s, "qm_max", "upstream:AV1E_SET_QM_MAX", "qm-max", 0, 15);
    codec_number(s, "quant_b_adapt", "upstream:AV1E_SET_QUANT_B_ADAPT",
                 "quant-b-adapt", 0, 1);
    codec_number(s, "disable_trellis_quant",
                 "upstream:AV1E_SET_DISABLE_TRELLIS_QUANT",
                 "disable-trellis-quant", 0, 3);
    codec_number(s, "enable_cdef", "upstream:AV1E_SET_ENABLE_CDEF",
                 "enable-cdef", 0, 3);
    flag("enable_restoration", "upstream:AV1E_SET_ENABLE_RESTORATION",
         "enable-restoration");
    codec_number(s, "loopfilter_control",
                 "upstream:AV1E_SET_LOOPFILTER_CONTROL", "loopfilter-control",
                 0, 3);
    flag("enable_tx64", "upstream:AV1E_SET_ENABLE_TX64", "enable-tx64");
    word("sb_size", "upstream:AV1E_SET_SUPERBLOCK_SIZE", "sb-size",
         {{"dynamic", "dynamic"}, {"64", "64"}, {"128", "128"}});
    codec_number(s, "denoise_noise_level",
                 "upstream:AV1E_SET_DENOISE_NOISE_LEVEL", "denoise-noise-level",
                 0, 50);
    flag("enable_dnl_denoising", "upstream:AV1E_SET_ENABLE_DNL_DENOISING",
         "enable-dnl-denoising");
    return s;
  }
};

int main(int argc, char **argv) {
  return bench_main<AvifEncoder<AVIF_CODEC_CHOICE_AOM, Settings>>(argc, argv);
}
