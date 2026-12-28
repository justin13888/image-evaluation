#include "avif_encode.hpp"

// SVT-AV1 only encodes 4:2:0, so there is no yuv setting and no lossless file.
struct Settings : AvifEncoderSettings {
  static SettingList<Settings> list() {
    auto s = AvifEncoderSettings::common<Settings>();
    s.choice("depth", "upstream:avifImage::depth", &Settings::depth,
             {{"8", 8}, {"10", 10}});

    // SVT-AV1's own settings, under its names. libavif passes them on as text.
    using C = const char *;
    const auto word = [&s](const char *name, const char *upstream,
                           const char *key,
                           std::vector<std::pair<std::string, C>> values) {
      s.choice_with<C>(name, upstream, std::move(values),
                       [key](Settings &settings, C value) {
                         settings.codec_options[key] = value;
                       });
    };
    const auto flag = [&word](const char *name, const char *upstream,
                              const char *key) {
      word(name, upstream, key, {{"true", "1"}, {"false", "0"}});
    };
    word("tune", "upstream:EbSvtAv1EncConfiguration::tune", "tune",
         {{"vq", "0"},
          {"psnr", "1"},
          {"ssim", "2"},
          {"iq", "3"},
          {"ms-ssim", "4"}});
    codec_number(s, "sharpness", "upstream:EbSvtAv1EncConfiguration::sharpness",
                 "sharpness", -7, 7);
    codec_number(s, "aq_mode", "upstream:EbSvtAv1EncConfiguration::aq_mode",
                 "aq-mode", 0, 2);
    flag("enable_variance_boost",
         "upstream:EbSvtAv1EncConfiguration::enable_variance_boost",
         "enable-variance-boost");
    codec_number(s, "variance_boost_strength",
                 "upstream:EbSvtAv1EncConfiguration::variance_boost_strength",
                 "variance-boost-strength", 1, 4);
    codec_number(s, "variance_octile",
                 "upstream:EbSvtAv1EncConfiguration::variance_octile",
                 "variance-octile", 1, 8);
    codec_number(s, "variance_boost_curve",
                 "upstream:EbSvtAv1EncConfiguration::variance_boost_curve",
                 "variance-boost-curve", 0, 2);
    flag("enable_qm", "upstream:EbSvtAv1EncConfiguration::enable_qm",
         "enable-qm");
    codec_number(s, "qm_min", "upstream:EbSvtAv1EncConfiguration::min_qm_level",
                 "qm-min", 0, 15);
    codec_number(s, "qm_max", "upstream:EbSvtAv1EncConfiguration::max_qm_level",
                 "qm-max", 0, 15);
    codec_number(s, "chroma_qm_min",
                 "upstream:EbSvtAv1EncConfiguration::min_chroma_qm_level",
                 "chroma-qm-min", 0, 15);
    codec_number(s, "chroma_qm_max",
                 "upstream:EbSvtAv1EncConfiguration::max_chroma_qm_level",
                 "chroma-qm-max", 0, 15);
    codec_number(s, "luma_y_dc_qindex_offset",
                 "upstream:EbSvtAv1EncConfiguration::luma_y_dc_qindex_offset",
                 "luma-y-dc-qindex-offset", -64, 63);
    codec_number(s, "chroma_u_dc_qindex_offset",
                 "upstream:EbSvtAv1EncConfiguration::chroma_u_dc_qindex_offset",
                 "chroma-u-dc-qindex-offset", -64, 63);
    codec_number(s, "chroma_u_ac_qindex_offset",
                 "upstream:EbSvtAv1EncConfiguration::chroma_u_ac_qindex_offset",
                 "chroma-u-ac-qindex-offset", -64, 63);
    codec_number(s, "chroma_v_dc_qindex_offset",
                 "upstream:EbSvtAv1EncConfiguration::chroma_v_dc_qindex_offset",
                 "chroma-v-dc-qindex-offset", -64, 63);
    codec_number(s, "chroma_v_ac_qindex_offset",
                 "upstream:EbSvtAv1EncConfiguration::chroma_v_ac_qindex_offset",
                 "chroma-v-ac-qindex-offset", -64, 63);
    word("max_tx_size", "upstream:EbSvtAv1EncConfiguration::max_tx_size",
         "max-tx-size", {{"32", "32"}, {"64", "64"}});
    s.number_with<float>(
        "ac_bias", "upstream:EbSvtAv1EncConfiguration::ac_bias", 0, 8,
        [](Settings &settings, float value) {
          settings.codec_options["ac-bias"] = std::to_string(value);
        });
    codec_number(s, "luminance_qp_bias",
                 "upstream:EbSvtAv1EncConfiguration::luminance_qp_bias",
                 "luminance-qp-bias", 0, 100);
    codec_number(s, "enable_dlf",
                 "upstream:EbSvtAv1EncConfiguration::enable_dlf_flag",
                 "enable-dlf", 0, 2);
    codec_number(s, "enable_cdef",
                 "upstream:EbSvtAv1EncConfiguration::cdef_level", "enable-cdef",
                 -1, 10);
    codec_number(
        s, "enable_restoration",
        "upstream:EbSvtAv1EncConfiguration::enable_restoration_filtering",
        "enable-restoration", -1, 1);
    flag("enable_intrabc", "upstream:EbSvtAv1EncConfiguration::enable_intrabc",
         "enable-intrabc");
    codec_number(s, "hbd_mds", "upstream:EbSvtAv1EncConfiguration::hbd_mds",
                 "hbd-mds", -1, 2);
    codec_number(s, "screen_content_mode",
                 "upstream:EbSvtAv1EncConfiguration::screen_content_mode",
                 "scm", 0, 3);
    codec_number(s, "fast_decode",
                 "upstream:EbSvtAv1EncConfiguration::fast_decode",
                 "fast-decode", 0, 2);
    codec_number(
        s, "film_grain",
        "upstream:EbSvtAv1EncConfiguration::film_grain_denoise_strength",
        "film-grain", 0, 50);
    codec_number(s, "film_grain_denoise",
                 "upstream:EbSvtAv1EncConfiguration::film_grain_denoise_apply",
                 "film-grain-denoise", 0, 1);
    flag("adaptive_film_grain",
         "upstream:EbSvtAv1EncConfiguration::adaptive_film_grain",
         "adaptive-film-grain");
    return s;
  }
};

int main(int argc, char **argv) {
  return bench_main<AvifEncoder<AVIF_CODEC_CHOICE_SVT, Settings>>(argc, argv);
}
