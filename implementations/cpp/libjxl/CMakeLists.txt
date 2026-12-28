cmake_minimum_required(VERSION 3.24)
project(bench-libjxl)
include(../../../harness/cpp/codec.cmake)

find_package(PkgConfig REQUIRED)
pkg_check_modules(JXL REQUIRED IMPORTED_TARGET libjxl)
pkg_check_modules(JXL_THREADS REQUIRED IMPORTED_TARGET libjxl_threads)
# libbrotlienc and libbrotlidec need libbrotlicommon but only name it under
# Requires.private, which pkg_check_modules does not follow. WHOLE_ARCHIVE makes
# its symbols available wherever it lands in the link order.
find_library(BROTLICOMMON_LIBRARY NAMES brotlicommon
             PATHS ${CMAKE_PREFIX_PATH} PATH_SUFFIXES lib64 lib
             NO_DEFAULT_PATH REQUIRED)
set(LIBS PkgConfig::JXL PkgConfig::JXL_THREADS
    "$<LINK_LIBRARY:WHOLE_ARCHIVE,${BROTLICOMMON_LIBRARY}>")
bench_binary(decode ${LIBS})
bench_binary(encode ${LIBS})
