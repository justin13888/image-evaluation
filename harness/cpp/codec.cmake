# Shared by every implementations/cpp/<codec>/CMakeLists.txt, so all C and C++
# codecs are compiled and linked the same way.

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_BUILD_TYPE Release)

# See cpu_target() in bench_lib/toolchain.py.
set(BENCH_CPU "$ENV{BENCH_CPU}")
if(NOT BENCH_CPU)
  set(BENCH_CPU native)
endif()
set(CMAKE_C_FLAGS_RELEASE "-O3 -march=${BENCH_CPU} -DNDEBUG")
set(CMAKE_CXX_FLAGS_RELEASE
    "-O3 -fstrict-aliasing -fomit-frame-pointer -march=${BENCH_CPU} -DNDEBUG")

include_directories("${CMAKE_CURRENT_LIST_DIR}")

find_package(ZLIB REQUIRED)
find_package(mimalloc REQUIRED)

# An upstream change that nobody has dealt with stops the build. The Rust codecs
# do the same in their build script.
if(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/codec.toml")
  add_custom_target(upstream-lock
    COMMAND cargo run --quiet --package upstream-lock -- check
            "${CMAKE_CURRENT_SOURCE_DIR}"
    WORKING_DIRECTORY "${CMAKE_CURRENT_LIST_DIR}/../.."
    VERBATIM)
else()
  add_custom_target(upstream-lock) # the null codec has no library
endif()

# bench_binary(<encode|decode> <libraries>...) builds bench-<codec>-<operation>
# from <operation>.cpp. Every binary gets the same allocator.
function(bench_binary operation)
  set(name ${PROJECT_NAME}-${operation})
  add_executable(${name} ${operation}.cpp)
  add_dependencies(${name} upstream-lock)
  target_link_libraries(${name} ${ARGN} ZLIB::ZLIB
    "$<LINK_LIBRARY:WHOLE_ARCHIVE,mimalloc-static>")
endfunction()

# Sets AVIF_LIBS to the vendored libavif and every AV1 library it was built with.
# find_package(libavif) would silently take a system copy instead, because the
# vendored static build installs no CMake config. libavif's codec registry refers
# to all of them, so each AVIF binary links the full set. An argument replaces
# dav1d (rav1d exports the same symbols).
macro(bench_find_avif)
  find_package(PkgConfig REQUIRED)
  pkg_check_modules(AVIF REQUIRED IMPORTED_TARGET libavif)
  pkg_check_modules(AOM REQUIRED IMPORTED_TARGET aom)
  pkg_check_modules(SVT_AV1 REQUIRED IMPORTED_TARGET SvtAv1Enc)
  pkg_check_modules(LIBGAV1 REQUIRED IMPORTED_TARGET libgav1)
  if(${ARGC} GREATER 0)
    set(AVIF_DAV1D ${ARGN})
  else()
    pkg_check_modules(DAV1D REQUIRED IMPORTED_TARGET dav1d)
    set(AVIF_DAV1D PkgConfig::DAV1D)
  endif()
  set(AVIF_LIBS PkgConfig::AVIF PkgConfig::AOM ${AVIF_DAV1D} PkgConfig::SVT_AV1
      PkgConfig::LIBGAV1 pthread dl m)
endmacro()
