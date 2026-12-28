#include <webp/decode.h>

#include "harness.hpp"

struct LibwebpDecoder {
  using Settings = NoSettings;
  Bytes file;

  LibwebpDecoder(const std::string &input, const Settings &, int)
      : file(read_file(input)) {}

  Bytes run() {
    int width, height;
    uint8_t *rgb = WebPDecodeRGB(file.data(), file.size(), &width, &height);
    require(rgb != nullptr, "WebPDecodeRGB failed");
    const Bytes pixels(rgb, rgb + static_cast<size_t>(width) * height * 3);
    WebPFree(rgb);
    return write_ppm(width, height, pixels);
  }
};

int main(int argc, char **argv) {
  return bench_main<LibwebpDecoder>(argc, argv);
}
