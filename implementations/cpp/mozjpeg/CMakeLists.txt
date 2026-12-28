cmake_minimum_required(VERSION 3.24)
project(bench-mozjpeg)
include(../../../harness/cpp/codec.cmake)

find_package(mozjpeg REQUIRED)
bench_binary(decode mozjpeg::jpeg-static)
bench_binary(encode mozjpeg::jpeg-static)
