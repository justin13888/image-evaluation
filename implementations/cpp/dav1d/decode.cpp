#include "avif_decode.hpp"

int main(int argc, char **argv) {
  return bench_main<AvifDecoder<AVIF_CODEC_CHOICE_DAV1D>>(argc, argv);
}
