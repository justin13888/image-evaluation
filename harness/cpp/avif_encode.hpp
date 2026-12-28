// Encodes AVIF through libavif, with the AV1 encoder and extra settings a codec
// names.
#pragma once

#include <avif/avif.h>

#include <map>

#include "harness.hpp"

struct AvifEncoderSettings {
  std::optional<int> quality;
  std::optional<int> speed;
  std::optional<int> tile_rows_log2;
  std::optional<int> tile_cols_log2;
  std::optional<bool> auto_tiling;
  std::optional<avifMatrixCoefficients> matrix;
  avifPixelFormat yuv = AVIF_PIXEL_FORMAT_YUV420;
  int depth = 8;
  /// Passed on to the AV1 encoder, by its own names.
  std::map<std::string, std::string> codec_options;

  /// What every AV1 encoder in libavif has. `S` is a codec's own settings.
  template <class S>
  static SettingList<S> common() {
    SettingList<S> s;
    s.number("quality", "upstream:avifEncoder::quality", &S::quality, 0, 100);
    s.number("speed", "upstream:avifEncoder::speed", &S::speed, 0, 10);
    s.number("tile_rows_log2", "upstream:avifEncoder::tileRowsLog2",
             &S::tile_rows_log2, 0, 6);
    s.number("tile_cols_log2", "upstream:avifEncoder::tileColsLog2",
             &S::tile_cols_log2, 0, 6);
    s.flag("auto_tiling", "upstream:avifEncoder::autoTiling", &S::auto_tiling);
    return s;
  }
};

/// A setting of the AV1 encoder behind libavif, as a number.
template <class S>
void codec_number(SettingList<S> &list, const char *name, const char *upstream,
                  const char *key, int low, int high) {
  list.template number_with<int>(
      name, upstream, low, high,
      [key](S &s, int value) { s.codec_options[key] = std::to_string(value); });
}

template <avifCodecChoice kCodec, class S>
class AvifEncoder {
 public:
  using Settings = S;

  AvifEncoder(const std::string &input, const Settings &settings, int threads)
      : photo_(read_ppm(input)), settings_(settings), threads_(threads) {}

  Bytes run() {
    avifImage *image = avifImageCreate(photo_.width, photo_.height,
                                       settings_.depth, settings_.yuv);
    require(image != nullptr, "avifImageCreate failed");
    if (settings_.matrix) image->matrixCoefficients = *settings_.matrix;

    avifRGBImage rgb;
    avifRGBImageSetDefaults(&rgb, image);
    rgb.format = AVIF_RGB_FORMAT_RGB;
    rgb.depth = 8;
    rgb.pixels = photo_.pixels.data();
    rgb.rowBytes = photo_.width * 3;
    check(avifImageRGBToYUV(image, &rgb), "avifImageRGBToYUV");

    avifEncoder *encoder = avifEncoderCreate();
    require(encoder != nullptr, "avifEncoderCreate failed");
    encoder->codecChoice = kCodec;
    encoder->maxThreads = threads_;
    if (settings_.quality) encoder->quality = *settings_.quality;
    if (settings_.speed) encoder->speed = *settings_.speed;
    if (settings_.tile_rows_log2) {
      encoder->tileRowsLog2 = *settings_.tile_rows_log2;
    }
    if (settings_.tile_cols_log2) {
      encoder->tileColsLog2 = *settings_.tile_cols_log2;
    }
    if (settings_.auto_tiling) encoder->autoTiling = *settings_.auto_tiling;
    for (const auto &[key, value] : settings_.codec_options) {
      check(avifEncoderSetCodecSpecificOption(encoder, key.c_str(),
                                              value.c_str()),
            key);
    }

    avifRWData data = AVIF_DATA_EMPTY;
    const avifResult result = avifEncoderWrite(encoder, image, &data);
    check(result, std::string("avifEncoderWrite: ") + encoder->diag.error);
    Bytes output(data.data, data.data + data.size);
    avifRWDataFree(&data);
    avifEncoderDestroy(encoder);
    avifImageDestroy(image);
    return output;
  }

 private:
  static void check(avifResult result, const std::string &what) {
    require(result == AVIF_RESULT_OK, what + ": " + avifResultToString(result));
  }

  Rgb photo_;
  Settings settings_;
  int threads_;
};
