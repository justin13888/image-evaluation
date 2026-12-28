#include "jpeg_wrapper.h"
// It needs the types above.
#include <map>

#include "jpeg_encode.hpp"

struct Settings : JpegSettings {
  std::optional<int> compress_profile;
  std::map<J_BOOLEAN_PARAM, bool> flags;
  std::map<J_INT_PARAM, int> numbers;
  std::map<J_FLOAT_PARAM, float> floats;

  static SettingList<Settings> list() {
    auto s = JpegSettings::common<Settings>();
    s.choice(
        "compress_profile", "upstream:JINT_COMPRESS_PROFILE",
        &Settings::compress_profile,
        {{"max-compression", JCP_MAX_COMPRESSION}, {"fastest", JCP_FASTEST}});

    const auto flag = [&s](const char *name, const char *upstream,
                           J_BOOLEAN_PARAM id) {
      s.choice_with<bool>(
          name, upstream, {{"true", true}, {"false", false}},
          [id](Settings &settings, bool on) { settings.flags[id] = on; });
    };
    flag("optimize_scans", "upstream:JBOOLEAN_OPTIMIZE_SCANS",
         JBOOLEAN_OPTIMIZE_SCANS);
    flag("trellis_quant", "upstream:JBOOLEAN_TRELLIS_QUANT",
         JBOOLEAN_TRELLIS_QUANT);
    flag("trellis_quant_dc", "upstream:JBOOLEAN_TRELLIS_QUANT_DC",
         JBOOLEAN_TRELLIS_QUANT_DC);
    flag("trellis_eob_opt", "upstream:JBOOLEAN_TRELLIS_EOB_OPT",
         JBOOLEAN_TRELLIS_EOB_OPT);
    flag("use_lambda_weight_tbl", "upstream:JBOOLEAN_USE_LAMBDA_WEIGHT_TBL",
         JBOOLEAN_USE_LAMBDA_WEIGHT_TBL);
    flag("use_scans_in_trellis", "upstream:JBOOLEAN_USE_SCANS_IN_TRELLIS",
         JBOOLEAN_USE_SCANS_IN_TRELLIS);
    flag("trellis_q_opt", "upstream:JBOOLEAN_TRELLIS_Q_OPT",
         JBOOLEAN_TRELLIS_Q_OPT);
    flag("overshoot_deringing", "upstream:JBOOLEAN_OVERSHOOT_DERINGING",
         JBOOLEAN_OVERSHOOT_DERINGING);

    const auto number = [&s](const char *name, const char *upstream,
                             J_INT_PARAM id, int low, int high) {
      s.number_with<int>(name, upstream, low, high,
                         [id](Settings &settings, int value) {
                           settings.numbers[id] = value;
                         });
    };
    number("base_quant_tbl_idx", "upstream:JINT_BASE_QUANT_TBL_IDX",
           JINT_BASE_QUANT_TBL_IDX, 0, 8);
    number("dc_scan_opt_mode", "upstream:JINT_DC_SCAN_OPT_MODE",
           JINT_DC_SCAN_OPT_MODE, 0, 2);
    number("trellis_freq_split", "upstream:JINT_TRELLIS_FREQ_SPLIT",
           JINT_TRELLIS_FREQ_SPLIT, 0, 63);
    number("trellis_num_loops", "upstream:JINT_TRELLIS_NUM_LOOPS",
           JINT_TRELLIS_NUM_LOOPS, 1, 50);

    const auto real = [&s](const char *name, const char *upstream,
                           J_FLOAT_PARAM id, double low, double high) {
      s.number_with<float>(name, upstream, low, high,
                           [id](Settings &settings, float value) {
                             settings.floats[id] = value;
                           });
    };
    real("lambda_log_scale1", "upstream:JFLOAT_LAMBDA_LOG_SCALE1",
         JFLOAT_LAMBDA_LOG_SCALE1, 0, 30);
    real("lambda_log_scale2", "upstream:JFLOAT_LAMBDA_LOG_SCALE2",
         JFLOAT_LAMBDA_LOG_SCALE2, 0, 30);
    real("trellis_delta_dc_weight", "upstream:JFLOAT_TRELLIS_DELTA_DC_WEIGHT",
         JFLOAT_TRELLIS_DELTA_DC_WEIGHT, 0, 1);
    return s;
  }

  void before_defaults(jpeg_compress_struct *cinfo) const {
    if (compress_profile) {
      jpeg_c_set_int_param(cinfo, JINT_COMPRESS_PROFILE, *compress_profile);
    }
  }

  void apply(jpeg_compress_struct *cinfo) const {
    if (progressive == false) {
      jpeg_c_set_bool_param(cinfo, JBOOLEAN_OPTIMIZE_SCANS, FALSE);
    }
    for (const auto &[id, on] : flags) jpeg_c_set_bool_param(cinfo, id, on);
    for (const auto &[id, value] : numbers) {
      jpeg_c_set_int_param(cinfo, id, value);
    }
    for (const auto &[id, value] : floats) {
      jpeg_c_set_float_param(cinfo, id, value);
    }
  }
};

int main(int argc, char **argv) {
  return bench_main<JpegEncoder<Settings>>(argc, argv);
}
