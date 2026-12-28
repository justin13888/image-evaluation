#include "harness.hpp"

// Copies the input: what the harness itself costs.
struct Null {
  using Settings = NoSettings;
  Bytes file;

  Null(const std::string &input, const Settings &, int)
      : file(read_file(input)) {}

  Bytes run() { return file; }
};

int main(int argc, char **argv) { return bench_main<Null>(argc, argv); }
