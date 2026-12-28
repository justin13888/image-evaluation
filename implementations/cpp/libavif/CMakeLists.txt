cmake_minimum_required(VERSION 3.24)
project(bench-libavif)
include(../../../harness/cpp/codec.cmake)

bench_find_avif()
bench_binary(decode ${AVIF_LIBS})
bench_binary(encode ${AVIF_LIBS})
