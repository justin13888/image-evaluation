cmake_minimum_required(VERSION 3.24)
project(bench-svt-av1)
include(../../../harness/cpp/codec.cmake)

# The binary picks SVT-AV1 inside libavif.
bench_find_avif()
bench_binary(encode ${AVIF_LIBS})
