// The encoder of libjpeg-turbo and mozjpeg, which share an API. Each encode.cpp
// includes its own jpeg_wrapper.h first, which checks that it got the right
// one.
#pragma once

#include "harness.hpp"

/// The settings both have.
struct JpegSettings {
  std::optional<int> quality;
  std::optional<bool> progressive;
  std::optional<int> subsampling;
  std::optional<bool> optimize_coding;
  std::optional<J_DCT_METHOD> dct_method;
  std::optional<int> smoothing_factor;

  /// `S` is a codec's own settings.
  template <class S>
  static SettingList<S> common() {
    SettingList<S> s;
    s.number("quality", "upstream:jpeg_set_quality", &S::quality, 1, 100);
    s.flag("progressive", "upstream:jpeg_simple_progression", &S::progressive);
    // Luma samples per chroma sample: 10 * across + down.
    s.choice("subsampling", "upstream:jpeg_compress_struct::comp_info",
             &S::subsampling,
             {{"420", 22}, {"422", 21}, {"440", 12}, {"444", 11}});
    s.flag("optimize_coding", "upstream:jpeg_compress_struct::optimize_coding",
           &S::optimize_coding);
    s.choice(
        "dct_method", "upstream:jpeg_compress_struct::dct_method",
        &S::dct_method,
        {{"islow", JDCT_ISLOW}, {"ifast", JDCT_IFAST}, {"float", JDCT_FLOAT}});
    s.number("smoothing_factor",
             "upstream:jpeg_compress_struct::smoothing_factor",
             &S::smoothing_factor, 0, 100);
    return s;
  }

  /// What has to come before jpeg_set_defaults, because it changes them.
  void before_defaults(jpeg_compress_struct *) const {}
  /// The codec's own settings. The common ones follow.
  void apply(jpeg_compress_struct *) const {}
};

inline void set_subsampling(jpeg_compress_struct *cinfo, int subsampling) {
  cinfo->comp_info[0].h_samp_factor = subsampling / 10;
  cinfo->comp_info[0].v_samp_factor = subsampling % 10;
  for (int i = 1; i < cinfo->num_components; ++i) {
    cinfo->comp_info[i].h_samp_factor = 1;
    cinfo->comp_info[i].v_samp_factor = 1;
  }
}

template <class S>
class JpegEncoder {
 public:
  using Settings = S;

  JpegEncoder(const std::string &input, const Settings &settings, int)
      : photo_(read_ppm(input)), settings_(settings) {}

  Bytes run() {
    jpeg_compress_struct cinfo;
    jpeg_error_mgr errors;  // prints the message and exits
    cinfo.err = jpeg_std_error(&errors);
    jpeg_create_compress(&cinfo);
    unsigned char *data = nullptr;
    unsigned long size = 0;
    jpeg_mem_dest(&cinfo, &data, &size);

    cinfo.image_width = photo_.width;
    cinfo.image_height = photo_.height;
    cinfo.input_components = 3;
    cinfo.in_color_space = JCS_RGB;
    settings_.before_defaults(&cinfo);
    jpeg_set_defaults(&cinfo);
    settings_.apply(&cinfo);
    if (settings_.quality) jpeg_set_quality(&cinfo, *settings_.quality, TRUE);
    if (settings_.progressive) {
      if (*settings_.progressive) {
        jpeg_simple_progression(&cinfo);
      } else {
        // mozjpeg is progressive unless its scans are removed.
        cinfo.scan_info = nullptr;
        cinfo.num_scans = 0;
      }
    }
    if (settings_.subsampling) set_subsampling(&cinfo, *settings_.subsampling);
    if (settings_.optimize_coding) {
      cinfo.optimize_coding = *settings_.optimize_coding;
    }
    if (settings_.dct_method) cinfo.dct_method = *settings_.dct_method;
    if (settings_.smoothing_factor) {
      cinfo.smoothing_factor = *settings_.smoothing_factor;
    }

    jpeg_start_compress(&cinfo, TRUE);
    while (cinfo.next_scanline < cinfo.image_height) {
      uint8_t *row =
          photo_.pixels.data() +
          static_cast<size_t>(cinfo.next_scanline) * photo_.width * 3;
      jpeg_write_scanlines(&cinfo, &row, 1);
    }
    jpeg_finish_compress(&cinfo);
    const Bytes output(data, data + size);
    free(data);
    jpeg_destroy_compress(&cinfo);
    return output;
  }

 private:
  Rgb photo_;
  Settings settings_;
};
