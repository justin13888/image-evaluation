cmake_minimum_required(VERSION 3.24)
project(bench-rav1d)
include(../../../harness/cpp/codec.cmake)

# rav1d is the Rust port of dav1d, built as a static library with the same C
# symbols. WHOLE_ARCHIVE brings all of them in up front, so that libavif's
# references to dav1d resolve to rav1d.
find_library(RAV1D_LIB NAMES rav1d
             PATHS ${CMAKE_PREFIX_PATH} PATH_SUFFIXES lib64 lib NO_DEFAULT_PATH REQUIRED)
bench_find_avif("$<LINK_LIBRARY:WHOLE_ARCHIVE,${RAV1D_LIB}>")
bench_binary(decode ${AVIF_LIBS})
