#
# Copyright (c) 2022 Nordic Semiconductor ASA
#
# SPDX-License-Identifier: Apache-2.0
#

cmake_minimum_required(VERSION 3.15)

# Read version from zcbor/VERSION file
file(READ "${CMAKE_CURRENT_SOURCE_DIR}/zcbor/VERSION" ZCBOR_VERSION_CONTENT)
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS
  "${CMAKE_CURRENT_SOURCE_DIR}/zcbor/VERSION")
string(STRIP "${ZCBOR_VERSION_CONTENT}" ZCBOR_VERSION)

project(zcbor VERSION ${ZCBOR_VERSION} LANGUAGES C)

# The sources use GCC attributes, which MSVC does not support. clang-cl
# supports them, and is not rejected here, since its compiler ID is Clang.
if(CMAKE_C_COMPILER_ID STREQUAL "MSVC")
  message(FATAL_ERROR "zcbor cannot be built with MSVC, because it uses "
    "GCC attributes. Use GCC or Clang instead.")
endif()

include(GNUInstallDirs)

option(ZCBOR_BUILD_SHARED "Build zcbor as a shared library" OFF)
option(ZCBOR_BUILD_SAMPLES "Build the samples (the pet sample runs zcbor.py)" OFF)

# zcbor compile-time configuration options
option(ZCBOR_CANONICAL "Assume canonical encoding (deterministic CBOR)" OFF)
option(ZCBOR_VERBOSE "Print log messages on encoding/decoding errors" OFF)
option(ZCBOR_ASSERTS "Enable asserts in zcbor" OFF)
option(ZCBOR_STOP_ON_ERROR "Enable stop_on_error functionality" OFF)
# ZCBOR_BIG_ENDIAN must match the target's byte order, so the default is
# taken from the target. CMAKE_C_BYTE_ORDER is empty if the byte order is
# unknown, e.g. when building for several macOS architectures at once.
if(CMAKE_VERSION VERSION_GREATER_EQUAL 3.20)
  if(CMAKE_C_BYTE_ORDER STREQUAL "BIG_ENDIAN")
    set(ZCBOR_TARGET_BIG_ENDIAN ON)
  else()
    set(ZCBOR_TARGET_BIG_ENDIAN OFF)
    if(NOT CMAKE_C_BYTE_ORDER STREQUAL "LITTLE_ENDIAN"
        AND NOT DEFINED ZCBOR_BIG_ENDIAN)
      message(WARNING "The target's byte order is unknown, so "
        "ZCBOR_BIG_ENDIAN is OFF by default. Set ZCBOR_BIG_ENDIAN=ON if the "
        "target is big-endian.")
    endif()
  endif()
else()
  include(TestBigEndian)
  test_big_endian(ZCBOR_TARGET_BIG_ENDIAN)
endif()
option(ZCBOR_BIG_ENDIAN "All decoded values are returned as big-endian"
  ${ZCBOR_TARGET_BIG_ENDIAN})
option(ZCBOR_MAP_SMART_SEARCH "Enable smart search for unordered maps" OFF)
option(ZCBOR_FRAGMENTS "Enable functions for fragmented strings" OFF)
# Keep the value if a parent project sets ZCBOR_MAX_SKIP_DEPTH before
# add_subdirectory(). Without the check, set(CACHE) would remove that value
# on the first configure (policy CMP0126).
if(NOT DEFINED ZCBOR_MAX_SKIP_DEPTH)
  set(ZCBOR_MAX_SKIP_DEPTH "" CACHE STRING "Max nesting depth for zcbor_any_skip() (empty: default)")
endif()

set(ZCBOR_SOURCES
  src/zcbor_common.c
  src/zcbor_decode.c
  src/zcbor_encode.c
  src/zcbor_print.c
)

if(ZCBOR_BUILD_SHARED)
  add_library(zcbor SHARED ${ZCBOR_SOURCES})
  set_target_properties(zcbor PROPERTIES
    WINDOWS_EXPORT_ALL_SYMBOLS ON
    VERSION ${PROJECT_VERSION}
    SOVERSION ${PROJECT_VERSION_MAJOR}.${PROJECT_VERSION_MINOR}
  )
else()
  add_library(zcbor STATIC ${ZCBOR_SOURCES})
  # Allow linking the static library into shared libraries, unless the user
  # chooses otherwise with CMAKE_POSITION_INDEPENDENT_CODE.
  if(NOT DEFINED CMAKE_POSITION_INDEPENDENT_CODE)
    set_target_properties(zcbor PROPERTIES POSITION_INDEPENDENT_CODE ON)
  endif()
endif()

# The headers need C11, also in the code that includes them
target_compile_features(zcbor PUBLIC c_std_11)

# Set include directories
target_include_directories(zcbor PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:${CMAKE_INSTALL_INCLUDEDIR}>
)

# Set compile definitions based on options
if(ZCBOR_CANONICAL)
  target_compile_definitions(zcbor PUBLIC ZCBOR_CANONICAL)
endif()
if(ZCBOR_VERBOSE)
  target_compile_definitions(zcbor PUBLIC ZCBOR_VERBOSE)
endif()
if(ZCBOR_ASSERTS)
  target_compile_definitions(zcbor PUBLIC ZCBOR_ASSERTS)
endif()
if(ZCBOR_STOP_ON_ERROR)
  target_compile_definitions(zcbor PUBLIC ZCBOR_STOP_ON_ERROR)
endif()
if(ZCBOR_BIG_ENDIAN)
  target_compile_definitions(zcbor PUBLIC ZCBOR_BIG_ENDIAN)
endif()
if(ZCBOR_MAP_SMART_SEARCH)
  target_compile_definitions(zcbor PUBLIC ZCBOR_MAP_SMART_SEARCH)
endif()
if(ZCBOR_FRAGMENTS)
  target_compile_definitions(zcbor PUBLIC ZCBOR_FRAGMENTS)
endif()
if(NOT ZCBOR_MAX_SKIP_DEPTH STREQUAL "")
  target_compile_definitions(zcbor PUBLIC ZCBOR_MAX_SKIP_DEPTH=${ZCBOR_MAX_SKIP_DEPTH})
endif()

if(ZCBOR_BUILD_SAMPLES)
  add_subdirectory(samples/hello_world)
  add_subdirectory(samples/pet)
endif()

# Install rules
install(TARGETS zcbor
  EXPORT zcborTargets
  ARCHIVE DESTINATION ${CMAKE_INSTALL_LIBDIR}
  LIBRARY DESTINATION ${CMAKE_INSTALL_LIBDIR}
  RUNTIME DESTINATION ${CMAKE_INSTALL_BINDIR}
)
install(DIRECTORY include/ DESTINATION ${CMAKE_INSTALL_INCLUDEDIR})

# Export the package for find_package
install(EXPORT zcborTargets
  FILE zcborTargets.cmake
  NAMESPACE zcbor::
  DESTINATION ${CMAKE_INSTALL_LIBDIR}/cmake/zcbor
)

include(CMakePackageConfigHelpers)
write_basic_package_version_file(
  "${CMAKE_CURRENT_BINARY_DIR}/zcborConfigVersion.cmake"
  VERSION "${PROJECT_VERSION}"
  COMPATIBILITY SameMinorVersion
)

configure_package_config_file(
  "${CMAKE_CURRENT_SOURCE_DIR}/cmake/zcborConfig.cmake.in"
  "${CMAKE_CURRENT_BINARY_DIR}/zcborConfig.cmake"
  INSTALL_DESTINATION ${CMAKE_INSTALL_LIBDIR}/cmake/zcbor
)

install(FILES
  "${CMAKE_CURRENT_BINARY_DIR}/zcborConfig.cmake"
  "${CMAKE_CURRENT_BINARY_DIR}/zcborConfigVersion.cmake"
  DESTINATION ${CMAKE_INSTALL_LIBDIR}/cmake/zcbor
)
