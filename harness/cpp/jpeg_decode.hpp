// The decoder of libjpeg-turbo and mozjpeg, which share an API. Each decode.cpp
// includes its own jpeg_wrapper.h first, which checks that it got the right
// one.
#pragma once

#include "harness.hpp"

class JpegDecoder {
 public:
  using Settings = NoSettings;

  JpegDecoder(const std::string &input, const Settings &, int)
      : file_(read_file(input)) {}

  Bytes run() {
    jpeg_decompress_struct cinfo;
    jpeg_error_mgr errors;  // prints the message and exits
    cinfo.err = jpeg_std_error(&errors);
    jpeg_create_decompress(&cinfo);
    jpeg_mem_src(&cinfo, file_.data(), file_.size());
    jpeg_read_header(&cinfo, TRUE);
    // Also for a grayscale file.
    cinfo.out_color_space = JCS_RGB;
    jpeg_start_decompress(&cinfo);

    const int width = cinfo.output_width;
    const int height = cinfo.output_height;
    require(cinfo.output_components == 3, "expected RGB");
    Bytes pixels(static_cast<size_t>(width) * height * 3);
    while (cinfo.output_scanline < cinfo.output_height) {
      uint8_t *row = pixels.data() +
                     static_cast<size_t>(cinfo.output_scanline) * width * 3;
      jpeg_read_scanlines(&cinfo, &row, 1);
    }
    jpeg_finish_decompress(&cinfo);
    jpeg_destroy_decompress(&cinfo);
    return write_ppm(width, height, pixels);
  }

 private:
  Bytes file_;
};
