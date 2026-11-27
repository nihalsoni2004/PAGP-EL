// Energy and momentum diagnostics (always computed in double precision).
#pragma once
#include "core/types.hpp"

namespace nbf {

struct Diag {
  double ke = 0, pe = 0, etot = 0;
  double px = 0, py = 0, pz = 0;
  double pscale = 0;  // sum m|v|, the natural scale for momentum errors
  bool sampled = false;
};

// Exact O(N^2) potential energy if n <= maxExactN, otherwise an estimate from
// `sample` evenly spaced particles (flagged in Diag::sampled).
Diag diagnostics(const Particles& p, double eps, int maxExactN = 6000, int sample = 1500);

double momentumNorm(const Diag& d);

}  // namespace nbf
