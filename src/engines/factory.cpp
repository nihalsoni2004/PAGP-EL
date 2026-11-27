#include <algorithm>
#include <cctype>
#include "engines/engine.hpp"

namespace nbf {

std::vector<EngineInfo> listEngines() {
  bool avx2 = make_e5() != nullptr, mpi = make_mpi_engine(7) != nullptr;
  return {
      {"E0", "serial_naive", "AoS, all N*N pairs, baseline (-O2)", false, true},
      {"E1", "serial_opt", "SoA + rsqrt-style math, -O3 -march=native, 1 thread", false, true},
      {"E2", "omp_static", "OpenMP parallel for, static schedule", false, true},
      {"E3", "omp_sched", "OpenMP runtime schedule (static/dynamic/guided)", false, true},
      {"E4", "omp_simd_auto", "OpenMP + #pragma omp simd (compiler vectorises)", false, true},
      {"E5", "omp_simd_avx2", "hand-written AVX2/FMA intrinsics", false, avx2},
      {"E6", "omp_tiled", "AVX2 + cache blocking", false, avx2},
      {"E7", "mpi_allgather", "MPI, blocking Allgatherv", true, mpi},
      {"E8", "mpi_ring_overlap", "MPI ring, Isend/Irecv overlap", true, mpi},
      {"E9", "hybrid_mpi_omp", "MPI ranks x OpenMP threads, AVX2 kernel", true, mpi},
      {"E10", "barnes_hut_serial", "octree, O(N log N), 1 thread", false, true},
      {"E11", "barnes_hut_omp", "octree, parallel build + walk", false, true},
  };
}

std::unique_ptr<IEngine> makeEngine(const std::string& keyIn) {
  std::string key = keyIn;
  for (auto& c : key) c = char(std::toupper((unsigned char)c));
  for (const auto& e : listEngines()) {
    std::string up = e.name;
    for (auto& c : up) c = char(std::toupper((unsigned char)c));
    if (key != e.id && key != up) continue;
    if (!e.available) return nullptr;
    int id = std::atoi(e.id.c_str() + 1);
    switch (id) {
      case 0: return make_e0();
      case 1: return make_e1();
      case 2: return make_e2();
      case 3: return make_e3();
      case 4: return make_e4();
      case 5: return make_e5();
      case 6: return make_e6();
      case 7: case 8: case 9: return make_mpi_engine(id);
      case 10: return make_e10();
      case 11: return make_e11();
    }
  }
  return nullptr;
}

}  // namespace nbf
