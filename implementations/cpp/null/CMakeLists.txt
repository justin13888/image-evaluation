cmake_minimum_required(VERSION 3.24)
project(bench-null)
include(../../../harness/cpp/codec.cmake)

bench_binary(decode)
bench_binary(encode)
