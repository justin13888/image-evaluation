// Decodes AVIF through libavif, with the AV1 decoder a subclass names.
#pragma once

#include <avif/avif.h>

#include "harness.hpp"

struct AvifDecoderSettings {
  bool planes = false;

  static SettingList<AvifDecoderSettings> list() {
    SettingList<AvifDecoderSettings> s;
    // Writes the YCbCr planes, to check them. Not a setting of the library.
    s.flag("planes", "", &AvifDecoderSettings::planes);
    return s;
  }
};

/// The decoded YCbCr planes, before any colour conversion, as the file
/// `_planes_exact` in bench_lib/execution/score.py reads:
/// "YCBCR <width> <height> <depth> <420|422|444|400>\n", then Y, Cb and Cr
/// without row padding. A sample is one byte at 8 bits, else two
/// (little-endian).
inline Bytes write_planes(const avifImage *image) {
  const char *chroma = nullptr;
  switch (image->yuvFormat) {
    case AVIF_PIXEL_FORMAT_YUV420:
      chroma = "420";
      break;
    case AVIF_PIXEL_FORMAT_YUV422:
      chroma = "422";
      break;
    case AVIF_PIXEL_FORMAT_YUV444:
      chroma = "444";
      break;
    case AVIF_PIXEL_FORMAT_YUV400:
      chroma = "400";
      break;
    default:
      require(false, "the image has no YCbCr planes");
  }
  const std::string header = "YCBCR " + std::to_string(image->width) + " " +
                             std::to_string(image->height) + " " +
                             std::to_string(image->depth) + " " + chroma + "\n";
  Bytes output(header.begin(), header.end());
  const size_t sample_bytes = image->depth > 8 ? 2 : 1;
  // A monochrome image has no chroma planes: their width and height are 0.
  for (int channel : {AVIF_CHAN_Y, AVIF_CHAN_U, AVIF_CHAN_V}) {
    const uint8_t *plane = avifImagePlane(image, channel);
    const size_t row_bytes = avifImagePlaneRowBytes(image, channel);
    const size_t width = avifImagePlaneWidth(image, channel) * sample_bytes;
    const uint32_t height = avifImagePlaneHeight(image, channel);
    for (uint32_t y = 0; y < height; ++y) {
      const uint8_t *row = plane + (y * row_bytes);
      output.insert(output.end(), row, row + width);
    }
  }
  return output;
}

template <avifCodecChoice kCodec>
class AvifDecoder {
 public:
  using Settings = AvifDecoderSettings;

  AvifDecoder(const std::string &input, const Settings &settings, int threads)
      : file_(read_file(input)), settings_(settings), threads_(threads) {}

  Bytes run() {
    avifDecoder *decoder = avifDecoderCreate();
    require(decoder != nullptr, "avifDecoderCreate failed");
    decoder->codecChoice = kCodec;
    decoder->maxThreads = threads_;
    check(avifDecoderSetIOMemory(decoder, file_.data(), file_.size()));
    check(avifDecoderParse(decoder));
    check(avifDecoderNextImage(decoder));

    Bytes output = settings_.planes ? write_planes(decoder->image)
                                    : to_ppm(decoder->image);
    avifDecoderDestroy(decoder);
    return output;
  }

 private:
  static void check(avifResult result) {
    require(result == AVIF_RESULT_OK, avifResultToString(result));
  }

  static Bytes to_ppm(const avifImage *image) {
    avifRGBImage rgb;
    avifRGBImageSetDefaults(&rgb, image);
    rgb.format = AVIF_RGB_FORMAT_RGB;
    rgb.depth = 8;
    check(avifRGBImageAllocatePixels(&rgb));
    check(avifImageYUVToRGB(image, &rgb));
    Bytes pixels;
    pixels.reserve(static_cast<size_t>(rgb.width) * rgb.height * 3);
    for (uint32_t y = 0; y < rgb.height; ++y) {
      const uint8_t *row = rgb.pixels + static_cast<size_t>(y) * rgb.rowBytes;
      pixels.insert(pixels.end(), row,
                    row + static_cast<size_t>(rgb.width) * 3);
    }
    avifRGBImageFreePixels(&rgb);
    return write_ppm(rgb.width, rgb.height, pixels);
  }

  Bytes file_;
  Settings settings_;
  int threads_;
};
