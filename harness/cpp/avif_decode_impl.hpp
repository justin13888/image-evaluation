// Shared AVIF decode base for libavif backends (aom, dav1d, rav1d, libgav1).
// The codec backend is selected via the constructor parameter.
#pragma once

#include <avif/avif.h>

#include <cstring>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>

#include "benchmark_harness.hpp"

/// The decoded YCbCr planes, before any colour conversion, as the file
/// `_planes_exact` in bench_lib/execution/score.py reads:
/// "YCBCR <width> <height> <depth> <420|422|444|400>\n", then Y, Cb and Cr
/// without row padding. A sample is one byte at 8 bits, else two
/// (little-endian).
inline std::vector<uint8_t> encode_ycbcr_planes(const avifImage *image) {
  const char *chroma;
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
      throw std::runtime_error("Decoded image has no YCbCr planes");
  }
  const std::string header = "YCBCR " + std::to_string(image->width) + " " +
                             std::to_string(image->height) + " " +
                             std::to_string(image->depth) + " " + chroma + "\n";
  std::vector<uint8_t> output(header.begin(), header.end());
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

class AvifDecodeBenchBase : public BenchmarkImplementation {
 public:
  explicit AvifDecodeBenchBase(avifCodecChoice codec) : codec_(codec) {}

  void prepare(const Args &args) override {
    input_data = read_binary_file(args.input);
    threads = args.threads;
    // Correctness check only: never set when timing.
    planes = param_bool(args, "planes", false);
  }

  std::vector<uint8_t> run(const Args &args) override {
    avifDecoder *decoder = avifDecoderCreate();
    if (!decoder) throw std::runtime_error("avifDecoderCreate failed");

    decoder->codecChoice = codec_;
    // libavif's own default is one thread, not all of them.
    decoder->maxThreads =
        threads > 0 ? threads : std::thread::hardware_concurrency();

    struct DecoderGuard {
      avifDecoder *d;
      ~DecoderGuard() { avifDecoderDestroy(d); }
    } guard{decoder};

    avifResult result =
        avifDecoderSetIOMemory(decoder, input_data.data(), input_data.size());
    if (result != AVIF_RESULT_OK) {
      throw std::runtime_error("avifDecoderSetIOMemory failed");
    }

    result = avifDecoderParse(decoder);
    if (result != AVIF_RESULT_OK) {
      throw std::runtime_error("avifDecoderParse failed");
    }

    result = avifDecoderNextImage(decoder);
    if (result != AVIF_RESULT_OK) {
      throw std::runtime_error("avifDecoderNextImage failed");
    }

    if (planes) return encode_ycbcr_planes(decoder->image);

    avifRGBImage rgb;
    avifRGBImageSetDefaults(&rgb, decoder->image);
    rgb.format = AVIF_RGB_FORMAT_RGB;
    rgb.depth = 8;

    avifRGBImageAllocatePixels(&rgb);
    result = avifImageYUVToRGB(decoder->image, &rgb);
    if (result != AVIF_RESULT_OK) {
      avifRGBImageFreePixels(&rgb);
      throw std::runtime_error("avifImageYUVToRGB failed");
    }

    std::vector<uint8_t> rgb_data;
    rgb_data.reserve(rgb.width * rgb.height * 3);
    for (uint32_t y = 0; y < rgb.height; ++y) {
      uint8_t *row = rgb.pixels + (y * rgb.rowBytes);
      rgb_data.insert(rgb_data.end(), row, row + (rgb.width * 3));
    }

    avifRGBImageFreePixels(&rgb);

    return encode_ppm_rgb8(rgb.width, rgb.height, rgb_data);
  }

 private:
  avifCodecChoice codec_;
  std::vector<uint8_t> input_data;
  int threads = 0;
  bool planes = false;
};
