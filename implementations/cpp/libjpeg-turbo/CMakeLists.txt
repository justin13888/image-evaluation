cmake_minimum_required(VERSION 3.24)
project(bench-libjpeg-turbo)
include(../../../harness/cpp/codec.cmake)

find_package(libjpeg-turbo REQUIRED)
bench_binary(decode libjpeg-turbo::jpeg-static)
bench_binary(encode libjpeg-turbo::jpeg-static)
