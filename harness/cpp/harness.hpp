// Everything the C++ codecs share: the command line, the timed loop, and PPM
// files. Mirrors harness/rust.
//
// A codec is a class with
//   using Settings = ...;            // has `static SettingList<Settings>
//   list()` Codec(const std::string &input, const Settings &, int threads);
//   std::vector<uint8_t> run();      // encode or decode once
// The constructor reads the input and is not repeated.
#pragma once

#include <zlib.h>

#include <cstdint>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <iterator>
#include <string>
#include <thread>
#include <vector>

#include "settings.hpp"

using Bytes = std::vector<uint8_t>;

inline Bytes read_file(const std::string &path) {
  std::ifstream file(path, std::ios::binary);
  require(file.good(), "cannot read " + path);
  return Bytes(std::istreambuf_iterator<char>(file), {});
}

/// A photo as 8-bit RGB, one row after the other.
struct Rgb {
  int width;
  int height;
  Bytes pixels;
};

inline Rgb read_ppm(const std::string &path) {
  std::ifstream file(path, std::ios::binary);
  require(file.good(), "cannot read " + path);
  std::string magic;
  int width = 0, height = 0, maximum = 0;
  file >> magic >> width >> height >> maximum;
  require(file.good() && magic == "P6" && width > 0 && height > 0,
          path + " is not a PPM image");
  // A higher maximum means two bytes per sample.
  require(maximum == 255, path + " is not 8 bits per sample");
  file.get();  // the single whitespace before the pixels, which may look alike
  Bytes pixels(static_cast<size_t>(width) * height * 3);
  file.read(reinterpret_cast<char *>(pixels.data()),
            static_cast<std::streamsize>(pixels.size()));
  require(static_cast<size_t>(file.gcount()) == pixels.size(),
          path + " ends too early");
  return {width, height, std::move(pixels)};
}

/// 8-bit RGB as a binary PPM.
inline Bytes write_ppm(uint32_t width, uint32_t height, const Bytes &pixels) {
  const size_t expected = static_cast<size_t>(width) * height * 3;
  require(pixels.size() == expected, "RGB needs " + std::to_string(expected) +
                                         " bytes, got " +
                                         std::to_string(pixels.size()));
  const std::string header =
      "P6\n" + std::to_string(width) + " " + std::to_string(height) + "\n255\n";
  Bytes output;
  output.reserve(header.size() + pixels.size());
  output.insert(output.end(), header.begin(), header.end());
  output.insert(output.end(), pixels.begin(), pixels.end());
  return output;
}

struct Args {
  std::string input;
  std::string output;
  std::vector<std::string> params;
  int iterations = 10;
  int warmup = 2;
  int threads = 0;
  bool discard = false;
};

inline Args parse_args(int argc, char **argv) {
  Args args;
  for (int i = 1; i < argc; ++i) {
    const std::string name = argv[i];
    if (name == "--discard") {
      args.discard = true;
      continue;
    }
    require(i + 1 < argc, name + " needs a value");
    const std::string value = argv[++i];
    if (name == "--input") {
      args.input = value;
    } else if (name == "--output") {
      args.output = value;
    } else if (name == "--param") {
      args.params.push_back(value);
    } else if (name == "--iterations") {
      args.iterations = std::stoi(value);
    } else if (name == "--warmup") {
      args.warmup = std::stoi(value);
    } else if (name == "--threads") {
      args.threads = std::stoi(value);
    } else {
      require(false, "unknown argument " + name);
    }
  }
  require(!args.input.empty() && !args.output.empty(),
          "--input and --output are required");
  return args;
}

/// The program of every codec. `--describe` prints its settings as JSON.
template <class Codec>
int bench_main(int argc, char **argv) {
  using Settings = typename Codec::Settings;
  try {
    if (argc > 1 && std::string(argv[1]) == "--describe") {
      std::cout << Settings::list().json() << std::endl;
      return 0;
    }
    const Args args = parse_args(argc, argv);
    const Settings settings = Settings::list().parse(args.params);
    int threads = args.threads;
    if (threads > 0) {
      setenv("OMP_NUM_THREADS", std::to_string(threads).c_str(), 1);
    } else {
      threads = static_cast<int>(std::thread::hardware_concurrency());
    }
    Codec codec(args.input, settings, threads);

    for (int i = 0; i < args.warmup; ++i) codec.run();
    for (int i = 0; i < args.iterations; ++i) {
      const Bytes output = codec.run();
      if (args.discard) {
        // Reading the output keeps the compiler from skipping the work.
        volatile auto sum = crc32(0L, output.data(), output.size());
        (void)sum;
      } else if (!output.empty()) {
        std::ofstream file(args.output, std::ios::binary);
        file.write(reinterpret_cast<const char *>(output.data()),
                   static_cast<std::streamsize>(output.size()));
        file.close();
        require(file.good(), "cannot write " + args.output);
      }
    }
  } catch (const std::exception &e) {
    std::cerr << "Error: " << e.what() << std::endl;
    return 1;
  }
  return 0;
}
