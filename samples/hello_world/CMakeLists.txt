#
# Copyright (c) 2022 Nordic Semiconductor ASA
#
# SPDX-License-Identifier: Apache-2.0
#

cmake_minimum_required(VERSION 3.13.1)
project(sample_hello_world LANGUAGES C)

add_executable(${PROJECT_NAME} src/main.c)

if(TARGET zcbor)
  # Built from zcbor's top-level CMakeLists.txt: use the zcbor library, so
  # that its configuration options apply to the sample too.
  target_link_libraries(${PROJECT_NAME} PRIVATE zcbor)
else()
  set(zcbor_src ../../src)
  target_sources(${PROJECT_NAME} PRIVATE
    ${zcbor_src}/zcbor_encode.c
    ${zcbor_src}/zcbor_decode.c
    ${zcbor_src}/zcbor_common.c
  )
  target_include_directories(${PROJECT_NAME} PRIVATE ../../include)
endif()
