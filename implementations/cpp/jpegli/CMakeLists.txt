cmake_minimum_required(VERSION 3.24)
project(bench-jpegli)
include(../../../harness/cpp/codec.cmake)

# jpegli's API headers are not installed and include each other relative to its
# source root ("lib/jpegli/encode.h"), so the source tree is on the include path.
# vendor/build_vendor.py puts the archives and generated headers into jpegli's own
# prefix.
get_filename_component(REPO_ROOT "${CMAKE_CURRENT_SOURCE_DIR}/../../.." ABSOLUTE)
set(JPEGLI_SRC "${REPO_ROOT}/vendor/jpegli")
set(JPEGLI_PREFIX "${REPO_ROOT}/vendor/install/jpegli")

# Only search jpegli's own prefix: libjxl installs a different libhwy.a into the
# common one.
foreach(lib jpegli_extras-internal jpegli-static jpegli_cms jpegli_threads hwy)
  find_library(${lib}_LIB NAMES ${lib} PATHS "${JPEGLI_PREFIX}/lib"
               NO_DEFAULT_PATH REQUIRED)
  list(APPEND JPEGLI_LIBS "${${lib}_LIB}")
endforeach()
find_package(Threads REQUIRED)

add_compile_definitions(
  JPEGLI_STATIC_DEFINE JPEGLI_CMS_STATIC_DEFINE JPEGLI_THREADS_STATIC_DEFINE)
include_directories(${JPEGLI_SRC} ${JPEGLI_SRC}/third_party/highway
  ${JPEGLI_PREFIX}/include/jpegli ${JPEGLI_PREFIX}/include)
# The static archives reference each other, so link them as one group. The decoder
# only scores XYB files, whose colours a plain libjpeg decode gets wrong.
set(LIBS -Wl,--start-group ${JPEGLI_LIBS} -Wl,--end-group Threads::Threads)
bench_binary(decode ${LIBS})
bench_binary(encode ${LIBS})
