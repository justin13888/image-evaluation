#include <spng.h>
#include <zlib.h>

#include <map>

#include "harness.hpp"

struct Settings {
  std::map<spng_option, int> options;
  std::optional<int> strategy;
  std::optional<int> filter;

  static SettingList<Settings> list() {
    SettingList<Settings> s;
    const auto option = [&s](const char *name, const char *upstream,
                             spng_option id, int low, int high) {
      s.number_with<int>(name, upstream, low, high,
                         [id](Settings &settings, int value) {
                           settings.options[id] = value;
                         });
    };
    option("compression", "upstream:SPNG_IMG_COMPRESSION_LEVEL",
           SPNG_IMG_COMPRESSION_LEVEL, 0, 9);
    option("window_bits", "upstream:SPNG_IMG_WINDOW_BITS", SPNG_IMG_WINDOW_BITS,
           9, 15);
    option("memory_level", "upstream:SPNG_IMG_MEM_LEVEL", SPNG_IMG_MEM_LEVEL, 1,
           9);
    s.choice("strategy", "upstream:SPNG_IMG_COMPRESSION_STRATEGY",
             &Settings::strategy,
             {{"default", Z_DEFAULT_STRATEGY},
              {"filtered", Z_FILTERED},
              {"huffman", Z_HUFFMAN_ONLY},
              {"rle", Z_RLE},
              {"fixed", Z_FIXED}});
    s.choice("filter", "upstream:SPNG_FILTER_CHOICE", &Settings::filter,
             {{"disabled", SPNG_DISABLE_FILTERING},
              {"none", SPNG_FILTER_CHOICE_NONE},
              {"sub", SPNG_FILTER_CHOICE_SUB},
              {"up", SPNG_FILTER_CHOICE_UP},
              {"avg", SPNG_FILTER_CHOICE_AVG},
              {"paeth", SPNG_FILTER_CHOICE_PAETH},
              {"all", SPNG_FILTER_CHOICE_ALL}});
    return s;
  }
};

struct SpngEncoder {
  using Settings = ::Settings;
  Rgb photo;
  Settings settings;

  SpngEncoder(const std::string &input, const Settings &s, int)
      : photo(read_ppm(input)), settings(s) {
    if (s.strategy) {
      settings.options[SPNG_IMG_COMPRESSION_STRATEGY] = *s.strategy;
    }
    if (s.filter) settings.options[SPNG_FILTER_CHOICE] = *s.filter;
  }

  static void check(int error) { require(error == 0, spng_strerror(error)); }

  Bytes run() {
    spng_ctx *ctx = spng_ctx_new(SPNG_CTX_ENCODER);
    require(ctx != nullptr, "spng_ctx_new failed");
    Bytes output;
    output.reserve(photo.pixels.size() / 2);
    check(spng_set_png_stream(
        ctx,
        [](spng_ctx *, void *user, void *data, size_t length) -> int {
          auto *out = static_cast<Bytes *>(user);
          const auto *bytes = static_cast<const uint8_t *>(data);
          out->insert(out->end(), bytes, bytes + length);
          return 0;
        },
        &output));
    spng_ihdr ihdr = {};
    ihdr.width = photo.width;
    ihdr.height = photo.height;
    ihdr.color_type = SPNG_COLOR_TYPE_TRUECOLOR;
    ihdr.bit_depth = 8;
    check(spng_set_ihdr(ctx, &ihdr));
    for (const auto &[id, value] : settings.options) {
      check(spng_set_option(ctx, id, value));
    }
    check(spng_encode_image(ctx, photo.pixels.data(), photo.pixels.size(),
                            SPNG_FMT_PNG, SPNG_ENCODE_FINALIZE));
    spng_ctx_free(ctx);
    return output;
  }
};

int main(int argc, char **argv) { return bench_main<SpngEncoder>(argc, argv); }
