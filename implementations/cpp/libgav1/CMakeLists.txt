cmake_minimum_required(VERSION 3.24)
project(bench-libgav1)
include(../../../harness/cpp/codec.cmake)

# The binary picks libgav1 inside libavif.
bench_find_avif()
bench_binary(decode ${AVIF_LIBS})
