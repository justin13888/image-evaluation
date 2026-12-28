cmake_minimum_required(VERSION 3.24)
project(bench-spng)
include(../../../harness/cpp/codec.cmake)

find_package(PkgConfig REQUIRED)
pkg_check_modules(SPNG libspng_static REQUIRED IMPORTED_TARGET)
bench_binary(decode PkgConfig::SPNG)
bench_binary(encode PkgConfig::SPNG)
