#include "harness.hpp"

// Copies the photo: what the harness itself costs.
struct Null {
  using Settings = NoSettings;
  Rgb photo;

  Null(const std::string &input, const Settings &, int)
      : photo(read_ppm(input)) {}

  Bytes run() { return photo.pixels; }
};

int main(int argc, char **argv) { return bench_main<Null>(argc, argv); }
