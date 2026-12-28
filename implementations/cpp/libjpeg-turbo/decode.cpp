#include "jpeg_wrapper.h"
// It needs the types above.
#include "jpeg_decode.hpp"

int main(int argc, char **argv) { return bench_main<JpegDecoder>(argc, argv); }
