// Common interface for every engine (E0..E11).
#pragma once
#include <memory>
#include <string>
#include <vector>
#include "core/types.hpp"

namespace nbf {

class IEngine {
 public:
  virtual ~IEngine() {}
  // Copy the initial state in and compute the first accelerations.
  // Throws std::invalid_argument for bad parameters (e.g. eps <= 0).
  virtual void init(const Particles& p, const Params& prm) = 0;
  // Advance one leapfrog (kick-drift-kick) step.
  virtual void step() = 0;
  // Full state. For MPI engines this is collective: every rank must call it.
  virtual void getState(Particles& out) = 0;
  virtual std::string name() const = 0;
  // FLOPs of one step using the 20-flops-per-interaction convention.
  virtual double flopsPerStep() const = 0;
  // Seconds spent waiting for communication since init (MPI engines only).
  virtual double commSeconds() const { return 0; }
  // Current accelerations (3n values: ax..., ay..., az...). Used by tests.
  virtual bool getAccel(std::vector<real>&) const { return false; }
  // Octree boxes (cx,cy,cz,half) for the demo overlay (Barnes-Hut only).
  virtual bool treeBoxes(std::vector<float>&, int, int) const { return false; }
};

struct EngineInfo {
  std::string id, name, description;
  bool needsMpi;
  bool available;  // false if it was not compiled in (no AVX2 / no MPI)
};

std::vector<EngineInfo> listEngines();
// key = "E5" or "omp_simd_avx2". Returns nullptr if unknown or unavailable.
std::unique_ptr<IEngine> makeEngine(const std::string& key);

// One creator per engine file.
std::unique_ptr<IEngine> make_e0();
std::unique_ptr<IEngine> make_e1();
std::unique_ptr<IEngine> make_e2();
std::unique_ptr<IEngine> make_e3();
std::unique_ptr<IEngine> make_e4();
std::unique_ptr<IEngine> make_e5();
std::unique_ptr<IEngine> make_e6();
std::unique_ptr<IEngine> make_mpi_engine(int which);  // 7, 8 or 9
std::unique_ptr<IEngine> make_e10();
std::unique_ptr<IEngine> make_e11();

}  // namespace nbf
