#include <jxl/decode.h>
#include <jxl/decode_cxx.h>
#include <jxl/thread_parallel_runner.h>
#include <jxl/thread_parallel_runner_cxx.h>

#include "harness.hpp"

struct LibjxlDecoder {
  using Settings = NoSettings;
  Bytes file;
  JxlThreadParallelRunnerPtr runner{nullptr};

  // One thread means the calling thread, as in encode.cpp.
  LibjxlDecoder(const std::string &input, const Settings &, int threads)
      : file(read_file(input)) {
    if (threads != 1) runner = JxlThreadParallelRunnerMake(nullptr, threads);
  }

  static void check(JxlDecoderStatus status, const char *what) {
    require(status == JXL_DEC_SUCCESS, std::string(what) + " failed");
  }

  Bytes run() {
    auto decoder = JxlDecoderMake(nullptr);
    check(JxlDecoderSubscribeEvents(decoder.get(),
                                    JXL_DEC_BASIC_INFO | JXL_DEC_FULL_IMAGE),
          "JxlDecoderSubscribeEvents");
    if (runner) {
      check(JxlDecoderSetParallelRunner(decoder.get(), JxlThreadParallelRunner,
                                        runner.get()),
            "JxlDecoderSetParallelRunner");
    }
    check(JxlDecoderSetInput(decoder.get(), file.data(), file.size()),
          "JxlDecoderSetInput");
    JxlDecoderCloseInput(decoder.get());

    const JxlPixelFormat format = {3, JXL_TYPE_UINT8, JXL_LITTLE_ENDIAN, 0};
    JxlBasicInfo info = {};
    Bytes pixels;
    while (true) {
      switch (JxlDecoderProcessInput(decoder.get())) {
        case JXL_DEC_BASIC_INFO:
          check(JxlDecoderGetBasicInfo(decoder.get(), &info),
                "JxlDecoderGetBasicInfo");
          break;
        case JXL_DEC_NEED_IMAGE_OUT_BUFFER: {
          size_t size;
          check(JxlDecoderImageOutBufferSize(decoder.get(), &format, &size),
                "JxlDecoderImageOutBufferSize");
          pixels.resize(size);
          check(JxlDecoderSetImageOutBuffer(decoder.get(), &format,
                                            pixels.data(), pixels.size()),
                "JxlDecoderSetImageOutBuffer");
          break;
        }
        case JXL_DEC_FULL_IMAGE:
          break;
        case JXL_DEC_SUCCESS:
          return write_ppm(info.xsize, info.ysize, pixels);
        default:
          require(false, "JxlDecoderProcessInput failed");
      }
    }
  }
};

int main(int argc, char **argv) {
  return bench_main<LibjxlDecoder>(argc, argv);
}
