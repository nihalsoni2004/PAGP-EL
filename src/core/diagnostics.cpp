#include "core/diagnostics.hpp"

#include <algorithm>
#include <cmath>

namespace nbf {

Diag diagnostics(const Particles& p, double eps, int maxExactN, int sample) {
  Diag d;
  const int n = p.n;
  const double eps2 = eps * eps;
  for (int i = 0; i < n; ++i) {
    double v2 = double(p.vx[i]) * p.vx[i] + double(p.vy[i]) * p.vy[i] + double(p.vz[i]) * p.vz[i];
    d.ke += 0.5 * p.m[i] * v2;
    d.px += p.m[i] * p.vx[i]; d.py += p.m[i] * p.vy[i]; d.pz += p.m[i] * p.vz[i];
    d.pscale += p.m[i] * std::sqrt(v2);
  }
  double pe = 0;
  if (n <= maxExactN) {
#pragma omp parallel for reduction(+ : pe) schedule(static)
    for (int i = 0; i < n; ++i) {
      double s = 0;
      for (int j = i + 1; j < n; ++j) {
        double dx = double(p.x[j]) - p.x[i], dy = double(p.y[j]) - p.y[i], dz = double(p.z[j]) - p.z[i];
        s += p.m[j] / std::sqrt(dx * dx + dy * dy + dz * dz + eps2);
      }
      pe -= p.m[i] * s;
    }
  } else {
    d.sampled = true;
    const int S = std::max(1, std::min(sample, n));
    const double stride = double(n) / S;
#pragma omp parallel for reduction(+ : pe) schedule(static)
    for (int k = 0; k < S; ++k) {
      int i = int(k * stride);
      double s = 0;
      for (int j = 0; j < n; ++j) {
        if (j == i) continue;
        double dx = double(p.x[j]) - p.x[i], dy = double(p.y[j]) - p.y[i], dz = double(p.z[j]) - p.z[i];
        s += p.m[j] / std::sqrt(dx * dx + dy * dy + dz * dz + eps2);
      }
      pe -= 0.5 * p.m[i] * s;  // each pair seen from both ends -> 1/2
    }
    pe *= double(n) / S;
  }
  d.pe = pe;
  d.etot = d.ke + d.pe;
  return d;
}

double momentumNorm(const Diag& d) { return std::sqrt(d.px * d.px + d.py * d.py + d.pz * d.pz); }

}  // namespace nbf
