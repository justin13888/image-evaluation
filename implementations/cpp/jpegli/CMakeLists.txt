cmake_minimum_required(VERSION 3.24)
project(bench-jpegli)

set(CMAKE_CXX_STANDARD 17)

# Aggressive optimization flags per README
set(CMAKE_CXX_FLAGS_RELEASE "-O3 -fstrict-aliasing -fomit-frame-pointer -march=native -DNDEBUG")
set(CMAKE_BUILD_TYPE Release)

include_directories(../../../harness/cpp)

# jpegli's API headers are not installed and include each other relative to its
# source root ("lib/jpegli/encode.h"), so the source tree is on the include path.
# The archives and generated headers (<jpeglib.h>, export macros) are staged into
# jpegli's own vendor prefix by vendor/build_vendor.py.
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

find_package(ZLIB REQUIRED)
find_package(mimalloc REQUIRED)
find_package(Threads REQUIRED)

# Encoder: the YCbCr / distance / chroma paths use jpegli's raw C API; the XYB
# variant uses jpegli::extras::EncodeJpeg. Decoder: jpegli::extras::DecodeJpeg
# plus the CMS (-> sRGB), used only to score XYB outputs, which a plain libjpeg
# decode would mis-colour.
foreach(op encode decode)
  add_executable(bench-jpegli-${op} ${op}.cpp)
  target_compile_definitions(bench-jpegli-${op} PRIVATE
    JPEGLI_STATIC_DEFINE JPEGLI_CMS_STATIC_DEFINE JPEGLI_THREADS_STATIC_DEFINE)
  target_include_directories(bench-jpegli-${op} PRIVATE
    ${JPEGLI_SRC} ${JPEGLI_SRC}/third_party/highway
    ${JPEGLI_PREFIX}/include/jpegli ${JPEGLI_PREFIX}/include)
  # The static archives reference each other, so link them as one group.
  target_link_libraries(bench-jpegli-${op}
    -Wl,--start-group ${JPEGLI_LIBS} -Wl,--end-group
    Threads::Threads ZLIB::ZLIB "$<LINK_LIBRARY:WHOLE_ARCHIVE,mimalloc-static>")
endforeach()
