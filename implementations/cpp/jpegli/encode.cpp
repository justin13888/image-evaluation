#include <cstring>

#include "harness.hpp"
// The C API, which is libjpeg's with a jpegli_ prefix.
#include "lib/jpegli/encode.h"
// What cjpegli uses. XYB files need the colour conversion that is only here.
#include "lib/cms/color_encoding_internal.h"
#include "lib/extras/enc/jpegli.h"
#include "lib/extras/packed_image.h"

struct Settings {
  std::optional<int> quality;
  std::optional<float> distance;
  bool chroma_tables = false;
  std::optional<int> progressive_level;
  std::optional<bool> optimize_coding;
  std::optional<bool> adaptive_quantization;
  std::optional<int> smoothing_factor;
  bool standard_tables = false;
  std::string subsampling;
  bool xyb = false;

  static SettingList<Settings> list() {
    SettingList<Settings> s;
    s.number("quality", "upstream:jpegli_set_quality", &Settings::quality, 1,
             100);
    s.number("distance", "upstream:jpegli_set_distance", &Settings::distance, 0,
             25);
    // Which function takes the quality. Through a distance, as in cjpegli, Cb
    // and Cr get a quantization table each; jpegli_set_quality gives them one.
    s.choice("quality_control", "upstream:jpegli_quality_to_distance",
             &Settings::chroma_tables,
             {{"quality", false}, {"distance", true}});
    s.number("progressive_level",
             "upstream:jpegli_set_progressive_level jpegli_simple_progression",
             &Settings::progressive_level, 0, 2);
    s.flag("optimize_coding", "upstream:JpegSettings::optimize_coding",
           &Settings::optimize_coding);
    s.flag("adaptive_quantization",
           "upstream:jpegli_enable_adaptive_quantization "
           "upstream:JpegSettings::use_adaptive_quantization",
           &Settings::adaptive_quantization);
    s.flag("standard_tables",
           "upstream:jpegli_use_standard_quant_tables "
           "upstream:JpegSettings::use_std_quant_tables",
           &Settings::standard_tables);
    s.number("smoothing_factor", "", &Settings::smoothing_factor, 0, 100);
    s.choice("subsampling", "upstream:JpegSettings::chroma_subsampling",
             &Settings::subsampling,
             {{"420", "420"}, {"422", "422"}, {"440", "440"}, {"444", "444"}});
    s.choice("color", "upstream:jpegli_set_xyb_mode JpegSettings::xyb",
             &Settings::xyb, {{"ycbcr", false}, {"xyb", true}});
    return s;
  }
};

class JpegliEncoder {
 public:
  using Settings = ::Settings;

  JpegliEncoder(const std::string &input, const Settings &settings, int)
      : photo_(read_ppm(input)), settings_(settings) {
    require(!(settings.quality && settings.distance),
            "quality and distance do not go together");
    if (settings.xyb) load_for_xyb();
  }

  Bytes run() { return settings_.xyb ? run_xyb() : run_ycbcr(); }

 private:
  Bytes run_ycbcr() {
    jpeg_compress_struct cinfo;
    jpeg_error_mgr errors;  // prints the message and exits
    cinfo.err = jpegli_std_error(&errors);
    jpegli_create_compress(&cinfo);
    unsigned char *data = nullptr;
    unsigned long size = 0;
    jpegli_mem_dest(&cinfo, &data, &size);

    cinfo.image_width = photo_.width;
    cinfo.image_height = photo_.height;
    cinfo.input_components = 3;
    cinfo.in_color_space = JCS_RGB;
    if (settings_.standard_tables) jpegli_use_standard_quant_tables(&cinfo);
    jpegli_set_defaults(&cinfo);
    if (settings_.distance) {
      jpegli_set_distance(&cinfo, *settings_.distance, TRUE);
    } else if (settings_.quality && settings_.chroma_tables) {
      jpegli_set_distance(&cinfo,
                          jpegli_quality_to_distance(*settings_.quality), TRUE);
    } else if (settings_.quality) {
      jpegli_set_quality(&cinfo, *settings_.quality, TRUE);
    }
    if (settings_.progressive_level) {
      jpegli_set_progressive_level(&cinfo, *settings_.progressive_level);
    }
    if (settings_.optimize_coding) {
      cinfo.optimize_coding = *settings_.optimize_coding;
    }
    if (settings_.adaptive_quantization) {
      jpegli_enable_adaptive_quantization(&cinfo,
                                          *settings_.adaptive_quantization);
    }
    if (settings_.smoothing_factor) {
      cinfo.smoothing_factor = *settings_.smoothing_factor;
    }
    if (!settings_.subsampling.empty()) {
      const std::string &s = settings_.subsampling;
      cinfo.comp_info[0].h_samp_factor = s == "420" || s == "422" ? 2 : 1;
      cinfo.comp_info[0].v_samp_factor = s == "420" || s == "440" ? 2 : 1;
      for (int i = 1; i < cinfo.num_components; ++i) {
        cinfo.comp_info[i].h_samp_factor = 1;
        cinfo.comp_info[i].v_samp_factor = 1;
      }
    }

    jpegli_start_compress(&cinfo, TRUE);
    while (cinfo.next_scanline < cinfo.image_height) {
      uint8_t *row =
          photo_.pixels.data() +
          static_cast<size_t>(cinfo.next_scanline) * photo_.width * 3;
      jpegli_write_scanlines(&cinfo, &row, 1);
    }
    jpegli_finish_compress(&cinfo);
    const Bytes output(data, data + size);
    free(data);
    jpegli_destroy_compress(&cinfo);
    return output;
  }

  void load_for_xyb() {
    ppf_.info.xsize = photo_.width;
    ppf_.info.ysize = photo_.height;
    ppf_.info.bits_per_sample = 8;
    ppf_.info.exponent_bits_per_sample = 0;
    ppf_.info.num_color_channels = 3;
    ppf_.info.alpha_bits = 0;
    ppf_.color_encoding =
        jpegli::ColorEncoding::SRGB(/*is_gray=*/false).ToExternal();
    ppf_.primary_color_representation =
        jpegli::extras::PackedPixelFile::kColorEncodingIsPrimary;
    const JpegliPixelFormat format = {/*num_channels=*/3, JPEGLI_TYPE_UINT8,
                                      JPEGLI_NATIVE_ENDIAN, /*align=*/0};
    auto image = jpegli::extras::PackedImage::Create(photo_.width,
                                                     photo_.height, format);
    require(image.ok(), "PackedImage::Create failed");
    jpegli::extras::PackedImage pixels = std::move(image).value_();
    std::memcpy(pixels.pixels(), photo_.pixels.data(), photo_.pixels.size());
    ppf_.frames.emplace_back(std::move(pixels));
  }

  Bytes run_xyb() {
    jpegli::extras::JpegSettings settings;
    settings.xyb = true;
    if (settings_.quality) settings.quality = *settings_.quality;
    if (settings_.distance) settings.distance = *settings_.distance;
    if (settings_.progressive_level) {
      settings.progressive_level = *settings_.progressive_level;
    }
    if (settings_.optimize_coding) {
      settings.optimize_coding = *settings_.optimize_coding;
    }
    if (settings_.adaptive_quantization) {
      settings.use_adaptive_quantization = *settings_.adaptive_quantization;
    }
    settings.use_std_quant_tables = settings_.standard_tables;
    settings.chroma_subsampling = settings_.subsampling;
    require(!settings_.smoothing_factor, "XYB takes no smoothing_factor");
    Bytes output;
    require(jpegli::extras::EncodeJpeg(ppf_, settings, nullptr, &output),
            "EncodeJpeg failed");
    return output;
  }

  Rgb photo_;
  Settings settings_;
  jpegli::extras::PackedPixelFile ppf_;
};

int main(int argc, char **argv) {
  return bench_main<JpegliEncoder>(argc, argv);
}
