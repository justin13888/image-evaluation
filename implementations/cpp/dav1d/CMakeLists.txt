cmake_minimum_required(VERSION 3.24)
project(bench-dav1d)
include(../../../harness/cpp/codec.cmake)

# The binary picks dav1d inside libavif.
bench_find_avif()
bench_binary(decode ${AVIF_LIBS})
