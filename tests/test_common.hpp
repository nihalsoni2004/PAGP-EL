// Tiny test helpers shared by test_all and test_mpi (no external framework).
#pragma once
#include <cmath>
#include <cstdio>
#include <string>
#include <vector>
#include "core/diagnostics.hpp"
#include "core/ic.hpp"
#include "engines/engine.hpp"

namespace tst {
using namespace nbf;

struct Result { std::string name; bool pass; std::string detail; };
inline std::vector<Result>& results() { static std::vector<Result> r; return r; }
inline void check(const std::string& name, bool ok, const std::string& detail = "") {
  results().push_back({name, ok, detail});
}
inline std::string fmt(const char* f, double a, double b = 0, double c = 0) {
  char buf[200]; std::snprintf(buf, sizeof buf, f, a, b, c); return buf;
}

// Tolerances (documented in docs/ARCHITECTURE.md, section "Validation").
// Positions are compared as  max|dx| / (RMS radius of the reference).
constexpr double kPosTol = kDouble ? 1e-6 : 1e-3;   // vs serial_naive
constexpr int kRefSteps = kDouble ? 1000 : 50;      // double: 1000 steps, float: short run

inline Particles runEngine(const std::string& id, const Particles& p0, const Params& prm, int steps) {
  auto e = makeEngine(id);
  if (!e) throw std::runtime_error("engine not available: " + id);
  e->init(p0, prm);
  for (int s = 0; s < steps; ++s) e->step();
  Particles out;
  e->getState(out);
  return out;
}

inline double posError(const Particles& a, const Particles& ref) {
  double rms = 0, mx = 0;
  for (int i = 0; i < ref.n; ++i) rms += double(ref.x[i]) * ref.x[i] + double(ref.y[i]) * ref.y[i] + double(ref.z[i]) * ref.z[i];
  rms = std::sqrt(rms / std::max(1, ref.n));
  if (rms == 0) rms = 1;
  for (int i = 0; i < ref.n; ++i) {
    mx = std::max(mx, std::fabs(double(a.x[i]) - ref.x[i]));
    mx = std::max(mx, std::fabs(double(a.y[i]) - ref.y[i]));
    mx = std::max(mx, std::fabs(double(a.z[i]) - ref.z[i]));
  }
  return mx / rms;
}

inline bool allFinite(const Particles& p) {
  for (int i = 0; i < p.n; ++i)
    if (!std::isfinite(double(p.x[i]) + p.y[i] + p.z[i] + p.vx[i] + p.vy[i] + p.vz[i])) return false;
  return true;
}

inline int printTable(int rank = 0) {
  int fails = 0;
  for (auto& r : results()) fails += r.pass ? 0 : 1;
  if (rank == 0) {
    std::printf("\n%-62s %-5s %s\n", "TEST", "", "DETAIL");
    std::printf("%s\n", std::string(100, '-').c_str());
    for (auto& r : results()) std::printf("%-62s %-5s %s\n", r.name.c_str(), r.pass ? "PASS" : "FAIL", r.detail.c_str());
    std::printf("%s\n%d checks, %d failed  (precision: %s)\n", std::string(100, '-').c_str(), int(results().size()), fails, kDouble ? "double" : "float");
  }
  return fails;
}
}  // namespace tst
