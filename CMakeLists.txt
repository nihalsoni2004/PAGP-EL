cmake_minimum_required(VERSION 3.16)
project(NBodyForge LANGUAGES CXX)

option(USE_DOUBLE   "Use double precision (validation build)" OFF)
option(ENABLE_MPI   "Build MPI engines E7-E9 (needs an MPI installation)" ON)
option(ENABLE_AVX2  "Build hand-written AVX2/FMA engines E5/E6" ON)
option(ENABLE_NATIVE "Compile with -march=native" ON)
option(BUILD_TESTS  "Build the test programs" ON)
set(NBF_OPT_FLAGS "-O3" CACHE STRING "Optimisation flags of the fast engines (used by the flag study)")

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release)
endif()
set(CMAKE_CXX_FLAGS_RELEASE "-DNDEBUG")
set(CMAKE_CXX_FLAGS_DEBUG "-g")

find_package(OpenMP REQUIRED)
find_package(Threads REQUIRED)

set(MPI_FOUND_OK OFF)
if(ENABLE_MPI)
  find_package(MPI COMPONENTS CXX)
  if(MPI_CXX_FOUND)
    set(MPI_FOUND_OK ON)
  else()
    message(WARNING "MPI not found: engines E7-E9 will not be built")
  endif()
endif()

execute_process(COMMAND git rev-parse --short HEAD WORKING_DIRECTORY ${CMAKE_SOURCE_DIR}
                OUTPUT_VARIABLE NBF_GIT OUTPUT_STRIP_TRAILING_WHITESPACE ERROR_QUIET)
if(NOT NBF_GIT)
  set(NBF_GIT "unknown")
endif()

# ---- flags -----------------------------------------------------------------
separate_arguments(FAST_FLAGS UNIX_COMMAND "${NBF_OPT_FLAGS}")
list(APPEND FAST_FLAGS -Wall -Wextra)
if(ENABLE_NATIVE)
  list(APPEND FAST_FLAGS -march=native)
elseif(ENABLE_AVX2)
  list(APPEND FAST_FLAGS -mavx2 -mfma)
endif()
set(COMMON_DEFS NBF_GIT_COMMIT="${NBF_GIT}")
if(USE_DOUBLE)
  list(APPEND COMMON_DEFS NBF_DOUBLE)
endif()
if(MPI_FOUND_OK)
  list(APPEND COMMON_DEFS NBF_MPI)
endif()
if(NOT ENABLE_AVX2 AND NOT ENABLE_NATIVE)
  message(STATUS "AVX2 engines disabled")
endif()

include_directories(${CMAKE_SOURCE_DIR}/src)

# ---- libraries ---------------------------------------------------------------
add_library(nbf_core STATIC src/core/ic.cpp src/core/diagnostics.cpp)
target_compile_options(nbf_core PRIVATE ${FAST_FLAGS})
target_compile_definitions(nbf_core PUBLIC ${COMMON_DEFS})
target_link_libraries(nbf_core PUBLIC OpenMP::OpenMP_CXX)

# The baseline E0 is deliberately compiled with plain -O2 and no -march=native.
add_library(nbf_baseline STATIC src/engines/e0_serial_naive.cpp)
target_compile_options(nbf_baseline PRIVATE -O2 -Wall -Wextra)
target_compile_definitions(nbf_baseline PUBLIC ${COMMON_DEFS})

add_library(nbf_engines STATIC
  src/engines/factory.cpp src/engines/e1_serial_opt.cpp src/engines/e2_e3_e4_omp.cpp
  src/engines/e5_e6_simd.cpp src/engines/e7_e8_e9_mpi.cpp src/engines/e10_e11_barnes_hut.cpp
  src/tree/octree.cpp)
target_compile_options(nbf_engines PRIVATE ${FAST_FLAGS})
target_compile_definitions(nbf_engines PUBLIC ${COMMON_DEFS})
target_link_libraries(nbf_engines PUBLIC nbf_core nbf_baseline OpenMP::OpenMP_CXX)
if(MPI_FOUND_OK)
  target_link_libraries(nbf_engines PUBLIC MPI::MPI_CXX)
endif()

# ---- programs ---------------------------------------------------------------
add_executable(nbf src/main.cpp)
target_compile_options(nbf PRIVATE ${FAST_FLAGS})
target_link_libraries(nbf PRIVATE nbf_engines)

add_executable(nbodyforge_server src/server/server.cpp)
target_compile_options(nbodyforge_server PRIVATE ${FAST_FLAGS})
target_link_libraries(nbodyforge_server PRIVATE nbf_engines Threads::Threads)

add_executable(bench_peak bench/peak_flops.cpp)
target_compile_options(bench_peak PRIVATE -O3 -Wall -Wextra -mavx2 -mfma)
target_link_libraries(bench_peak PRIVATE OpenMP::OpenMP_CXX)
add_executable(bench_stream bench/stream_triad.cpp)
target_compile_options(bench_stream PRIVATE -O3 -Wall -Wextra -march=native)
target_link_libraries(bench_stream PRIVATE OpenMP::OpenMP_CXX)

if(BUILD_TESTS)
  enable_testing()
  add_executable(test_all tests/test_all.cpp)
  target_compile_options(test_all PRIVATE ${FAST_FLAGS})
  target_link_libraries(test_all PRIVATE nbf_engines)
  add_test(NAME unit_and_validation COMMAND test_all)
  if(MPI_FOUND_OK)
    add_executable(test_mpi tests/test_mpi.cpp)
    target_compile_options(test_mpi PRIVATE ${FAST_FLAGS})
    target_link_libraries(test_mpi PRIVATE nbf_engines)
    foreach(R 1 2 4)
      add_test(NAME mpi_${R}_ranks
               COMMAND ${MPIEXEC_EXECUTABLE} --oversubscribe -np ${R} $<TARGET_FILE:test_mpi>)
    endforeach()
  endif()
endif()
