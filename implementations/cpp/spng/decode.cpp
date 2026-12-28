#include <spng.h>

#include "harness.hpp"

struct SpngDecoder {
  using Settings = NoSettings;
  Bytes file;

  SpngDecoder(const std::string &input, const Settings &, int)
      : file(read_file(input)) {}

  static void check(int error) { require(error == 0, spng_strerror(error)); }

  Bytes run() {
    spng_ctx *ctx = spng_ctx_new(0);
    require(ctx != nullptr, "spng_ctx_new failed");
    check(spng_set_png_buffer(ctx, file.data(), file.size()));
    spng_ihdr ihdr;
    check(spng_get_ihdr(ctx, &ihdr));
    size_t size;
    check(spng_decoded_image_size(ctx, SPNG_FMT_RGB8, &size));
    Bytes pixels(size);
    check(spng_decode_image(ctx, pixels.data(), size, SPNG_FMT_RGB8, 0));
    spng_ctx_free(ctx);
    return write_ppm(ihdr.width, ihdr.height, pixels);
  }
};

int main(int argc, char **argv) { return bench_main<SpngDecoder>(argc, argv); }
