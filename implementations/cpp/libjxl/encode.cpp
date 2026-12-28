#include <jxl/encode.h>
#include <jxl/encode_cxx.h>
#include <jxl/thread_parallel_runner.h>
#include <jxl/thread_parallel_runner_cxx.h>

#include <map>

#include "harness.hpp"

struct Settings {
  std::optional<float> distance;
  std::map<JxlEncoderFrameSettingId, int> options;

  static SettingList<Settings> list() {
    SettingList<Settings> s;
    // 0 is lossless.
    s.number("distance", "upstream:JxlEncoderSetFrameDistance",
             &Settings::distance, 0, 25);
    const auto option = [&s](const char *name, const char *upstream,
                             JxlEncoderFrameSettingId id, int low, int high) {
      s.number_with<int>(name, upstream, low, high,
                         [id](Settings &settings, int value) {
                           settings.options[id] = value;
                         });
    };
    // -1 is the encoder's own choice.
    option("effort", "upstream:JXL_ENC_FRAME_SETTING_EFFORT",
           JXL_ENC_FRAME_SETTING_EFFORT, 1, 10);
    option("decoding_speed", "upstream:JXL_ENC_FRAME_SETTING_DECODING_SPEED",
           JXL_ENC_FRAME_SETTING_DECODING_SPEED, 0, 4);
    option("resampling", "upstream:JXL_ENC_FRAME_SETTING_RESAMPLING",
           JXL_ENC_FRAME_SETTING_RESAMPLING, -1, 8);
    option("photon_noise", "upstream:JXL_ENC_FRAME_SETTING_PHOTON_NOISE",
           JXL_ENC_FRAME_SETTING_PHOTON_NOISE, 0, 102400);
    option("dots", "upstream:JXL_ENC_FRAME_SETTING_DOTS",
           JXL_ENC_FRAME_SETTING_DOTS, -1, 1);
    option("patches", "upstream:JXL_ENC_FRAME_SETTING_PATCHES",
           JXL_ENC_FRAME_SETTING_PATCHES, -1, 1);
    option("epf", "upstream:JXL_ENC_FRAME_SETTING_EPF",
           JXL_ENC_FRAME_SETTING_EPF, -1, 3);
    option("gaborish", "upstream:JXL_ENC_FRAME_SETTING_GABORISH",
           JXL_ENC_FRAME_SETTING_GABORISH, -1, 1);
    option("modular", "upstream:JXL_ENC_FRAME_SETTING_MODULAR",
           JXL_ENC_FRAME_SETTING_MODULAR, -1, 1);
    option("group_order", "upstream:JXL_ENC_FRAME_SETTING_GROUP_ORDER",
           JXL_ENC_FRAME_SETTING_GROUP_ORDER, -1, 1);
    option("responsive", "upstream:JXL_ENC_FRAME_SETTING_RESPONSIVE",
           JXL_ENC_FRAME_SETTING_RESPONSIVE, -1, 1);
    option("progressive_ac", "upstream:JXL_ENC_FRAME_SETTING_PROGRESSIVE_AC",
           JXL_ENC_FRAME_SETTING_PROGRESSIVE_AC, -1, 1);
    option("qprogressive_ac", "upstream:JXL_ENC_FRAME_SETTING_QPROGRESSIVE_AC",
           JXL_ENC_FRAME_SETTING_QPROGRESSIVE_AC, -1, 1);
    option("progressive_dc", "upstream:JXL_ENC_FRAME_SETTING_PROGRESSIVE_DC",
           JXL_ENC_FRAME_SETTING_PROGRESSIVE_DC, -1, 2);
    option("channel_colors_global_percent",
           "upstream:JXL_ENC_FRAME_SETTING_CHANNEL_COLORS_GLOBAL_PERCENT",
           JXL_ENC_FRAME_SETTING_CHANNEL_COLORS_GLOBAL_PERCENT, -1, 100);
    option("channel_colors_group_percent",
           "upstream:JXL_ENC_FRAME_SETTING_CHANNEL_COLORS_GROUP_PERCENT",
           JXL_ENC_FRAME_SETTING_CHANNEL_COLORS_GROUP_PERCENT, -1, 100);
    option("palette_colors", "upstream:JXL_ENC_FRAME_SETTING_PALETTE_COLORS",
           JXL_ENC_FRAME_SETTING_PALETTE_COLORS, -1, 70913);
    option("lossy_palette", "upstream:JXL_ENC_FRAME_SETTING_LOSSY_PALETTE",
           JXL_ENC_FRAME_SETTING_LOSSY_PALETTE, -1, 1);
    option("color_transform", "upstream:JXL_ENC_FRAME_SETTING_COLOR_TRANSFORM",
           JXL_ENC_FRAME_SETTING_COLOR_TRANSFORM, -1, 2);
    option("modular_color_space",
           "upstream:JXL_ENC_FRAME_SETTING_MODULAR_COLOR_SPACE",
           JXL_ENC_FRAME_SETTING_MODULAR_COLOR_SPACE, -1, 41);
    option("modular_group_size",
           "upstream:JXL_ENC_FRAME_SETTING_MODULAR_GROUP_SIZE",
           JXL_ENC_FRAME_SETTING_MODULAR_GROUP_SIZE, -1, 3);
    option("modular_predictor",
           "upstream:JXL_ENC_FRAME_SETTING_MODULAR_PREDICTOR",
           JXL_ENC_FRAME_SETTING_MODULAR_PREDICTOR, -1, 15);
    option("modular_ma_tree_learning_percent",
           "upstream:JXL_ENC_FRAME_SETTING_MODULAR_MA_TREE_LEARNING_PERCENT",
           JXL_ENC_FRAME_SETTING_MODULAR_MA_TREE_LEARNING_PERCENT, -1, 1000);
    option("modular_nb_prev_channels",
           "upstream:JXL_ENC_FRAME_SETTING_MODULAR_NB_PREV_CHANNELS",
           JXL_ENC_FRAME_SETTING_MODULAR_NB_PREV_CHANNELS, -1, 11);
    option("buffering", "upstream:JXL_ENC_FRAME_SETTING_BUFFERING",
           JXL_ENC_FRAME_SETTING_BUFFERING, -1, 3);
    option("disable_perceptual_heuristics",
           "upstream:JXL_ENC_FRAME_SETTING_DISABLE_PERCEPTUAL_HEURISTICS",
           JXL_ENC_FRAME_SETTING_DISABLE_PERCEPTUAL_HEURISTICS, 0, 1);
    return s;
  }
};

struct LibjxlEncoder {
  using Settings = ::Settings;
  Rgb photo;
  Settings settings;
  JxlThreadParallelRunnerPtr runner{nullptr};

  LibjxlEncoder(const std::string &input, const Settings &s, int threads)
      : photo(read_ppm(input)), settings(s) {
    // One thread means the calling thread, as in the other codecs: a pool of
    // one would work on a second thread, whose memory glibc reuses between
    // passes instead of returning it.
    if (threads != 1) runner = JxlThreadParallelRunnerMake(nullptr, threads);
  }

  static void check(JxlEncoderStatus status, const char *what) {
    require(status == JXL_ENC_SUCCESS, std::string(what) + " failed");
  }

  Bytes run() {
    auto encoder = JxlEncoderMake(nullptr);
    if (runner) {
      check(JxlEncoderSetParallelRunner(encoder.get(), JxlThreadParallelRunner,
                                        runner.get()),
            "JxlEncoderSetParallelRunner");
    }
    // Effort 10 is an expert option.
    JxlEncoderAllowExpertOptions(encoder.get());

    const bool lossless = settings.distance == 0.0f;
    JxlBasicInfo info;
    JxlEncoderInitBasicInfo(&info);
    info.xsize = photo.width;
    info.ysize = photo.height;
    info.bits_per_sample = 8;
    // Lossy files store XYB, which would round a lossless one.
    info.uses_original_profile = lossless ? JXL_TRUE : JXL_FALSE;
    check(JxlEncoderSetBasicInfo(encoder.get(), &info),
          "JxlEncoderSetBasicInfo");
    JxlColorEncoding color = {};
    JxlColorEncodingSetToSRGB(&color, /*is_gray=*/JXL_FALSE);
    check(JxlEncoderSetColorEncoding(encoder.get(), &color),
          "JxlEncoderSetColorEncoding");

    JxlEncoderFrameSettings *frame =
        JxlEncoderFrameSettingsCreate(encoder.get(), nullptr);
    if (lossless) {
      check(JxlEncoderSetFrameLossless(frame, JXL_TRUE),
            "JxlEncoderSetFrameLossless");
    } else if (settings.distance) {
      check(JxlEncoderSetFrameDistance(frame, *settings.distance),
            "JxlEncoderSetFrameDistance");
    }
    for (const auto &[id, value] : settings.options) {
      check(JxlEncoderFrameSettingsSetOption(frame, id, value),
            "JxlEncoderFrameSettingsSetOption");
    }

    const JxlPixelFormat format = {3, JXL_TYPE_UINT8, JXL_LITTLE_ENDIAN, 0};
    check(JxlEncoderAddImageFrame(frame, &format, photo.pixels.data(),
                                  photo.pixels.size()),
          "JxlEncoderAddImageFrame");
    JxlEncoderCloseInput(encoder.get());

    Bytes output;
    Bytes chunk(4096);
    JxlEncoderStatus status = JXL_ENC_NEED_MORE_OUTPUT;
    while (status == JXL_ENC_NEED_MORE_OUTPUT) {
      uint8_t *next = chunk.data();
      size_t left = chunk.size();
      status = JxlEncoderProcessOutput(encoder.get(), &next, &left);
      output.insert(output.end(), chunk.data(), next);
    }
    check(status, "JxlEncoderProcessOutput");
    return output;
  }
};

int main(int argc, char **argv) {
  return bench_main<LibjxlEncoder>(argc, argv);
}
