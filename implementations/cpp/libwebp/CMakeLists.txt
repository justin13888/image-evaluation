cmake_minimum_required(VERSION 3.24)
project(bench-libwebp)
include(../../../harness/cpp/codec.cmake)

find_package(WebP REQUIRED)
bench_binary(decode WebP::webp)
bench_binary(encode WebP::webp)
