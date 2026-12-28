#include "jpeg_wrapper.h"
// It needs the types above.
#include "jpeg_encode.hpp"

struct Settings : JpegSettings {
  std::optional<int> lossless_predictor;

  static SettingList<Settings> list() {
    auto s = JpegSettings::common<Settings>();
    s.number("lossless_predictor", "upstream:jpeg_enable_lossless",
             &Settings::lossless_predictor, 1, 7);
    return s;
  }

  void apply(jpeg_compress_struct *cinfo) const {
    if (!lossless_predictor) return;
    // YCbCr would round, so store RGB as it is.
    jpeg_set_colorspace(cinfo, JCS_RGB);
    jpeg_enable_lossless(cinfo, *lossless_predictor, /*point_transform=*/0);
  }
};

int main(int argc, char **argv) {
  return bench_main<JpegEncoder<Settings>>(argc, argv);
}
