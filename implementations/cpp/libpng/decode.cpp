#include <png.h>

#include <cstring>

#include "harness.hpp"

struct LibpngDecoder {
  using Settings = NoSettings;
  Bytes file;

  LibpngDecoder(const std::string &input, const Settings &, int)
      : file(read_file(input)) {}

  struct Reader {
    const Bytes &data;
    size_t offset;
  };

  Bytes run() {
    // Without an error handler, libpng prints the message and aborts.
    png_structp png = png_create_read_struct(PNG_LIBPNG_VER_STRING, nullptr,
                                             nullptr, nullptr);
    png_infop info = png_create_info_struct(png);
    require(png && info, "cannot start libpng");
    Reader reader{file, 0};
    png_set_read_fn(png, &reader,
                    [](png_structp p, png_bytep out, png_size_t length) {
                      auto *r = static_cast<Reader *>(png_get_io_ptr(p));
                      if (r->offset + length > r->data.size()) {
                        png_error(p, "the file ends too early");
                      }
                      std::memcpy(out, r->data.data() + r->offset, length);
                      r->offset += length;
                    });
    png_read_info(png, info);
    const int width = png_get_image_width(png, info);
    const int height = png_get_image_height(png, info);

    // Whatever the file holds, return 8-bit RGB. Some encoders write a palette
    // when a photo has few colours.
    png_set_expand(png);
    png_set_strip_16(png);
    png_set_gray_to_rgb(png);
    png_set_strip_alpha(png);
    png_read_update_info(png, info);

    const size_t row_bytes = png_get_rowbytes(png, info);
    Bytes pixels(row_bytes * height);
    std::vector<png_bytep> rows(height);
    for (int y = 0; y < height; ++y) rows[y] = pixels.data() + y * row_bytes;
    png_read_image(png, rows.data());
    png_read_end(png, nullptr);
    png_destroy_read_struct(&png, &info, nullptr);
    return write_ppm(width, height, pixels);
  }
};

int main(int argc, char **argv) {
  return bench_main<LibpngDecoder>(argc, argv);
}
