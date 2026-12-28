#include "avif_decode.hpp"

// rav1d has the same C functions as dav1d and is linked in its place.
int main(int argc, char **argv) {
  return bench_main<AvifDecoder<AVIF_CODEC_CHOICE_DAV1D>>(argc, argv);
}
