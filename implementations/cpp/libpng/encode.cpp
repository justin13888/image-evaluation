#include <png.h>
#include <zlib.h>

#include "harness.hpp"

struct Settings {
  std::optional<int> compression;
  std::optional<int> strategy;
  std::optional<int> memory_level;
  std::optional<int> window_bits;
  std::optional<int> filter;

  static SettingList<Settings> list() {
    SettingList<Settings> s;
    s.number("compression", "upstream:png_set_compression_level",
             &Settings::compression, 0, 9);
    s.choice("strategy", "upstream:png_set_compression_strategy",
             &Settings::strategy,
             {{"default", Z_DEFAULT_STRATEGY},
              {"filtered", Z_FILTERED},
              {"huffman", Z_HUFFMAN_ONLY},
              {"rle", Z_RLE},
              {"fixed", Z_FIXED}});
    s.number("memory_level", "upstream:png_set_compression_mem_level",
             &Settings::memory_level, 1, 9);
    s.number("window_bits", "upstream:png_set_compression_window_bits",
             &Settings::window_bits, 8, 15);
    s.choice("filter", "upstream:png_set_filter", &Settings::filter,
             {{"none", PNG_FILTER_NONE},
              {"sub", PNG_FILTER_SUB},
              {"up", PNG_FILTER_UP},
              {"avg", PNG_FILTER_AVG},
              {"paeth", PNG_FILTER_PAETH},
              {"fast", PNG_FAST_FILTERS},
              {"all", PNG_ALL_FILTERS}});
    return s;
  }
};

struct LibpngEncoder {
  using Settings = ::Settings;
  Rgb photo;
  Settings settings;

  LibpngEncoder(const std::string &input, const Settings &s, int)
      : photo(read_ppm(input)), settings(s) {}

  Bytes run() {
    Bytes output;
    // Without an error handler, libpng prints the message and aborts.
    png_structp png = png_create_write_struct(PNG_LIBPNG_VER_STRING, nullptr,
                                              nullptr, nullptr);
    png_infop info = png_create_info_struct(png);
    require(png && info, "cannot start libpng");
    png_set_write_fn(
        png, &output,
        [](png_structp p, png_bytep data, png_size_t length) {
          auto *out = static_cast<Bytes *>(png_get_io_ptr(p));
          out->insert(out->end(), data, data + length);
        },
        [](png_structp) {});
    png_set_IHDR(png, info, photo.width, photo.height, 8, PNG_COLOR_TYPE_RGB,
                 PNG_INTERLACE_NONE, PNG_COMPRESSION_TYPE_DEFAULT,
                 PNG_FILTER_TYPE_DEFAULT);
    if (settings.compression) {
      png_set_compression_level(png, *settings.compression);
    }
    if (settings.strategy) {
      png_set_compression_strategy(png, *settings.strategy);
    }
    if (settings.memory_level) {
      png_set_compression_mem_level(png, *settings.memory_level);
    }
    if (settings.window_bits) {
      png_set_compression_window_bits(png, *settings.window_bits);
    }
    if (settings.filter) {
      png_set_filter(png, PNG_FILTER_TYPE_BASE, *settings.filter);
    }
    png_write_info(png, info);
    const size_t row_bytes = static_cast<size_t>(photo.width) * 3;
    for (int y = 0; y < photo.height; ++y) {
      png_write_row(png, photo.pixels.data() + y * row_bytes);
    }
    png_write_end(png, nullptr);
    png_destroy_write_struct(&png, &info);
    return output;
  }
};

int main(int argc, char **argv) {
  return bench_main<LibpngEncoder>(argc, argv);
}
