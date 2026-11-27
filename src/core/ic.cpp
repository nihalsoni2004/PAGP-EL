#include "core/ic.hpp"

#include <algorithm>
#include <cmath>
#include <numeric>
#include <stdexcept>

#include "core/rng.hpp"

namespace nbf {

static const double kPi = 3.14159265358979323846;

void recenter(Particles& p) {
  double M = 0, cx = 0, cy = 0, cz = 0, px = 0, py = 0, pz = 0;
  for (int i = 0; i < p.n; ++i) {
    M += p.m[i];
    cx += p.m[i] * p.x[i]; cy += p.m[i] * p.y[i]; cz += p.m[i] * p.z[i];
    px += p.m[i] * p.vx[i]; py += p.m[i] * p.vy[i]; pz += p.m[i] * p.vz[i];
  }
  if (M <= 0) return;
  for (int i = 0; i < p.n; ++i) {
    p.x[i] -= real(cx / M); p.y[i] -= real(cy / M); p.z[i] -= real(cz / M);
    p.vx[i] -= real(px / M); p.vy[i] -= real(py / M); p.vz[i] -= real(pz / M);
  }
}

// random unit vector
static void randDir(Rng& r, double& dx, double& dy, double& dz) {
  double c = r.uniform(-1, 1), phi = r.uniform(0, 2 * kPi), s = std::sqrt(1 - c * c);
  dx = s * std::cos(phi); dy = s * std::sin(phi); dz = c;
}

// Plummer sphere (Aarseth, Henon & Wielen 1974 recipe), N-body units.
static Particles plummer(int n, Rng& rng) {
  Particles p; p.resize(n);
  const double rscale = 3.0 * kPi / 16.0;           // virial radius scaling
  const double vscale = std::sqrt(1.0 / rscale);
  for (int i = 0; i < n; ++i) {
    double r;
    do {
      double u = rng.uniform(1e-10, 1.0);
      r = 1.0 / std::sqrt(std::pow(u, -2.0 / 3.0) - 1.0);
    } while (r > 20.0);  // cut the far tail
    double dx, dy, dz; randDir(rng, dx, dy, dz);
    p.x[i] = real(r * dx * rscale); p.y[i] = real(r * dy * rscale); p.z[i] = real(r * dz * rscale);
    double q, g;
    do { q = rng.uniform(); g = rng.uniform(0, 0.1); } while (g > q * q * std::pow(1 - q * q, 3.5));
    double v = q * std::sqrt(2.0) * std::pow(1 + r * r, -0.25);
    randDir(rng, dx, dy, dz);
    p.vx[i] = real(v * dx * vscale); p.vy[i] = real(v * dy * vscale); p.vz[i] = real(v * dz * vscale);
    p.m[i] = real(1.0 / n);
  }
  recenter(p);
  return p;
}

// One rotating disk galaxy appended to `p` starting at index `start`.
// Particle `start` is a heavy central body ("bulge"), the rest is an
// exponential disk on near-circular orbits.
static void appendDisk(Particles& p, int start, int count, double galaxyMass, double Rd,
                       double eps, const double c[3], const double v0[3], double tiltRad, Rng& rng) {
  if (count <= 0) return;
  const double Mc = 0.3 * galaxyMass, Md = galaxyMass - Mc;
  const int nd = count - 1;
  // central body
  p.m[start] = real(Mc);
  std::vector<double> rad(nd), ang(nd);
  const double Rmax = 5 * Rd, norm = 1 - std::exp(-Rmax / Rd);
  for (int k = 0; k < nd; ++k) {
    rad[k] = -Rd * std::log(1 - rng.uniform() * norm);
    ang[k] = rng.uniform(0, 2 * kPi);
  }
  // enclosed mass from the rank of each radius (cheap & good enough)
  std::vector<int> order(nd);
  std::iota(order.begin(), order.end(), 0);
  std::sort(order.begin(), order.end(), [&](int a, int b) { return rad[a] < rad[b]; });
  std::vector<double> menc(nd);
  for (int r = 0; r < nd; ++r) menc[order[r]] = Mc + Md * (r + 0.5) / nd;

  const double ct = std::cos(tiltRad), st = std::sin(tiltRad);
  auto put = [&](int idx, double x, double y, double z, double vx, double vy, double vz) {
    // tilt: rotate about the x-axis
    double y2 = ct * y - st * z, z2 = st * y + ct * z;
    double vy2 = ct * vy - st * vz, vz2 = st * vy + ct * vz;
    p.x[idx] = real(x + c[0]); p.y[idx] = real(y2 + c[1]); p.z[idx] = real(z2 + c[2]);
    p.vx[idx] = real(vx + v0[0]); p.vy[idx] = real(vy2 + v0[1]); p.vz[idx] = real(vz2 + v0[2]);
  };
  put(start, 0, 0, 0, 0, 0, 0);
  for (int k = 0; k < nd; ++k) {
    double r = rad[k], phi = ang[k];
    double vc = std::sqrt(menc[k] * r * r / std::pow(r * r + eps * eps, 1.5));
    double sig = 0.05 * vc;
    put(start + 1 + k, r * std::cos(phi), r * std::sin(phi), rng.normal() * 0.04 * Rd,
        -vc * std::sin(phi) + sig * rng.normal(), vc * std::cos(phi) + sig * rng.normal(),
        sig * rng.normal());
    p.m[start + 1 + k] = real(Md / nd);
  }
}

static Particles disk(int n, Rng& rng, double eps) {
  Particles p; p.resize(n);
  const double c[3] = {0, 0, 0}, v[3] = {0, 0, 0};
  appendDisk(p, 0, n, 1.0, 0.6, eps, c, v, 0.0, rng);
  recenter(p);
  return p;
}

static Particles collision(int n, Rng& rng, double eps) {
  Particles p; p.resize(n);
  const int n1 = n / 2, n2 = n - n1;
  const double c1[3] = {-2.0, -0.4, 0}, v1[3] = {0.30, 0.05, 0};
  const double c2[3] = {2.0, 0.4, 0.3}, v2[3] = {-0.30, -0.05, 0};
  appendDisk(p, 0, n1, 0.5, 0.45, eps, c1, v1, 0.0, rng);
  appendDisk(p, n1, n2, 0.5, 0.45, eps, c2, v2, 0.9, rng);  // second disk tilted ~50 deg
  recenter(p);
  return p;
}

static Particles uniformCube(int n, Rng& rng) {
  Particles p; p.resize(n);
  for (int i = 0; i < n; ++i) {
    p.x[i] = real(rng.uniform(-1, 1)); p.y[i] = real(rng.uniform(-1, 1)); p.z[i] = real(rng.uniform(-1, 1));
    p.vx[i] = real(0.05 * rng.normal()); p.vy[i] = real(0.05 * rng.normal()); p.vz[i] = real(0.05 * rng.normal());
    p.m[i] = real(1.0 / n);
  }
  recenter(p);
  return p;
}

// Heavy central body (the "sun", mass 1) and light planets on circular orbits.
static Particles solar(int n, Rng& rng) {
  Particles p; p.resize(n);
  p.m[0] = 1;
  for (int i = 1; i < n; ++i) {
    double r = 0.3 + 0.9 * (i - 1) / std::max(1, n - 2), phi = rng.uniform(0, 2 * kPi);
    double vc = std::sqrt(1.0 / r);
    p.x[i] = real(r * std::cos(phi)); p.y[i] = real(r * std::sin(phi)); p.z[i] = real(0.01 * rng.normal());
    p.vx[i] = real(-vc * std::sin(phi)); p.vy[i] = real(vc * std::cos(phi));
    p.m[i] = real(1e-3 / std::max(1, n - 1));
  }
  recenter(p);
  return p;
}

Particles makeIC(const std::string& name, int n, uint64_t seed, double eps) {
  if (n < 0) throw std::invalid_argument("n must be >= 0");
  Rng rng(seed);
  if (name == "plummer") return plummer(n, rng);
  if (name == "disk") return disk(n, rng, eps);
  if (name == "collision") return collision(n, rng, eps);
  if (name == "uniform") return uniformCube(n, rng);
  if (name == "solar") return solar(n, rng);
  throw std::invalid_argument("unknown initial condition: " + name);
}

}  // namespace nbf
