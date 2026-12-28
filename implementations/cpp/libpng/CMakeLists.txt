cmake_minimum_required(VERSION 3.24)
project(bench-libpng)
include(../../../harness/cpp/codec.cmake)

# libpng.a may lack PIC relocations.
add_link_options(-no-pie)
find_package(PNG REQUIRED)
bench_binary(decode PNG::PNG)
bench_binary(encode PNG::PNG)
