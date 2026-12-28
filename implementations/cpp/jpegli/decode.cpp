#include "harness.hpp"
#include "lib/base/memory_manager.h"
#include "lib/base/rect.h"
#include "lib/cms/cms.h"
#include "lib/cms/color_encoding_internal.h"
#include "lib/extras/dec/jpegli.h"
#include "lib/extras/image.h"
#include "lib/extras/image_color_transform.h"
#include "lib/extras/packed_image.h"
#include "lib/extras/packed_image_convert.h"

// Reads the pixels as they are stored, then converts them with the colour
// profile in the file. That is what an XYB file needs; a plain JPEG is already
// sRGB.
class JpegliDecoder {
 public:
  using Settings = NoSettings;

  JpegliDecoder(const std::string &input, const Settings &, int)
      : file_(read_file(input)) {}

  Bytes run() {
    PackedPixelFile ppf;
    jpegli::extras::JpegDecompressParams params;
    params.output_data_type = JPEGLI_TYPE_UINT8;
    params.force_rgb = true;
    require(jpegli::extras::DecodeJpeg(file_, params, nullptr, &ppf),
            "DecodeJpeg failed");
    jpegli::ColorEncoding encoding;
    require(jpegli::extras::GetColorEncoding(ppf, &encoding),
            "unusable colour profile");
    if (!encoding.IsSRGB()) ppf = to_srgb(ppf, encoding);

    const jpegli::extras::PackedImage &image = ppf.frames.at(0).color;
    const auto *pixels = static_cast<const uint8_t *>(image.pixels());
    return write_ppm(image.xsize, image.ysize,
                     Bytes(pixels, pixels + image.pixels_size));
  }

 private:
  using PackedPixelFile = jpegli::extras::PackedPixelFile;

  static PackedPixelFile to_srgb(const PackedPixelFile &ppf,
                                 const jpegli::ColorEncoding &encoding) {
    static JpegliMemoryManager memory{
        nullptr, [](void *, size_t size) { return malloc(size); },
        [](void *, void *address) { free(address); }};
    const size_t width = ppf.info.xsize;
    const size_t height = ppf.info.ysize;
    auto in_or = jpegli::Image3F::Create(&memory, width, height);
    auto out_or = jpegli::Image3F::Create(&memory, width, height);
    require(in_or.ok() && out_or.ok(), "Image3F::Create failed");
    jpegli::Image3F in = std::move(in_or).value_();
    jpegli::Image3F out = std::move(out_or).value_();
    const jpegli::ColorEncoding &srgb = jpegli::ColorEncoding::SRGB(false);
    require(jpegli::extras::ConvertPackedPixelFileToImage3F(ppf, &in),
            "ConvertPackedPixelFileToImage3F failed");
    require(jpegli::ApplyColorTransform(
                encoding, jpegli::extras::GetIntensityTarget(ppf, encoding), in,
                /*black=*/nullptr, jpegli::Rect(in), srgb,
                *JpegliGetDefaultCms(), /*pool=*/nullptr, &out),
            "ApplyColorTransform failed");
    const JpegliPixelFormat format = {/*num_channels=*/3, JPEGLI_TYPE_UINT8,
                                      JPEGLI_NATIVE_ENDIAN, /*align=*/0};
    auto result = jpegli::extras::ConvertImage3FToPackedPixelFile(
        out, srgb, format, /*pool=*/nullptr);
    require(result.ok(), "ConvertImage3FToPackedPixelFile failed");
    return std::move(result).value_();
  }

  Bytes file_;
};

int main(int argc, char **argv) {
  return bench_main<JpegliDecoder>(argc, argv);
}
