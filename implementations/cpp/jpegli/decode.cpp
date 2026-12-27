#include <cstdlib>
#include <cstring>
#include <stdexcept>
#include <vector>

#include "benchmark_harness.hpp"
// jpegli's decoder (via jpegli::extras::DecodeJpeg) is the only JPEG decoder
// here that can invert XYB: it reads the embedded XYB ICC and hands back the
// raw samples, then the CMS conversion below turns them into sRGB. A plain
// libjpeg decode of an XYB JPEG yields wrong colours, so XYB outputs are routed
// to this decoder for metric scoring (see REFERENCE_DECODERS override).
#include "lib/base/memory_manager.h"
#include "lib/base/rect.h"
#include "lib/cms/cms.h"
#include "lib/cms/color_encoding_internal.h"
#include "lib/extras/dec/jpegli.h"
#include "lib/extras/image.h"
#include "lib/extras/image_color_transform.h"
#include "lib/extras/packed_image.h"
#include "lib/extras/packed_image_convert.h"

namespace {
void *BenchAlloc(void * /*opaque*/, size_t size) { return malloc(size); }
void BenchFree(void * /*opaque*/, void *address) { free(address); }
JpegliMemoryManager g_memory_manager{nullptr, &BenchAlloc, &BenchFree};

using jpegli::extras::PackedPixelFile;

PackedPixelFile to_srgb(const PackedPixelFile &ppf,
                        const jpegli::ColorEncoding &encoding) {
  const size_t w = ppf.info.xsize;
  const size_t h = ppf.info.ysize;
  auto in_or = jpegli::Image3F::Create(&g_memory_manager, w, h);
  auto out_or = jpegli::Image3F::Create(&g_memory_manager, w, h);
  if (!in_or.ok() || !out_or.ok()) {
    throw std::runtime_error("jpegli decode: image allocation failed");
  }
  jpegli::Image3F in = std::move(in_or).value_();
  jpegli::Image3F out = std::move(out_or).value_();
  const jpegli::ColorEncoding &srgb = jpegli::ColorEncoding::SRGB(false);
  if (!jpegli::extras::ConvertPackedPixelFileToImage3F(ppf, &in) ||
      !jpegli::ApplyColorTransform(
          encoding, jpegli::extras::GetIntensityTarget(ppf, encoding), in,
          /*black=*/nullptr, jpegli::Rect(in), srgb, *JpegliGetDefaultCms(),
          /*pool=*/nullptr, &out)) {
    throw std::runtime_error("jpegli decode: convert to sRGB failed");
  }
  JpegliPixelFormat format = {/*num_channels=*/3, JPEGLI_TYPE_UINT8,
                              JPEGLI_NATIVE_ENDIAN, /*align=*/0};
  auto result = jpegli::extras::ConvertImage3FToPackedPixelFile(
      out, srgb, format, /*pool=*/nullptr);
  if (!result.ok()) {
    throw std::runtime_error("jpegli decode: sRGB packing failed");
  }
  return std::move(result).value_();
}
}  // namespace

class JpegliDecodeBench : public BenchmarkImplementation {
 public:
  std::string name() const override { return "jpegli-decode"; }

  void prepare(const Args &args) override {
    input_data = read_binary_file(args.input);
  }

  std::vector<uint8_t> run(const Args &args) override {
    PackedPixelFile ppf;
    jpegli::extras::JpegDecompressParams dparams;
    dparams.output_data_type = JPEGLI_TYPE_UINT8;
    dparams.force_rgb = true;
    if (!jpegli::extras::DecodeJpeg(input_data, dparams, nullptr, &ppf)) {
      throw std::runtime_error("jpegli decode: DecodeJpeg failed");
    }

    // DecodeJpeg returns raw samples (XYB, for XYB JPEGs) plus the embedded
    // ICC; it does not colour-manage. Convert to 8-bit sRGB through the CMS so
    // the PPM handed to iqa-cli is correct sRGB regardless of the encode
    // colorspace. An ordinary YCbCr JPEG is already sRGB and passes through.
    jpegli::ColorEncoding encoding;
    if (!jpegli::extras::GetColorEncoding(ppf, &encoding)) {
      throw std::runtime_error("jpegli decode: unusable colour encoding");
    }
    if (!encoding.IsSRGB()) {
      ppf = to_srgb(ppf, encoding);
    }

    const jpegli::extras::PackedImage &color = ppf.frames.at(0).color;
    int w = static_cast<int>(color.xsize);
    int h = static_cast<int>(color.ysize);
    std::vector<uint8_t> rgb(color.pixels_size);
    std::memcpy(rgb.data(), color.pixels(), color.pixels_size);
    return encode_ppm_rgb8(w, h, rgb);
  }

 private:
  std::vector<uint8_t> input_data;
};

int main(int argc, char **argv) {
  JpegliDecodeBench bench;
  return run_benchmark(argc, argv, bench);
}
