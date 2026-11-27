// E0 serial_naive -- the BASELINE every speedup is measured against.
// Array-of-Structures, all N*N pairs (including i==j), a real division and
// sqrt per pair. Compiled with plain -O2 (no -march=native), see CMakeLists.
#include <cmath>
#include <stdexcept>
#include "engines/engine.hpp"

namespace nbf {
namespace {

struct Body { real x, y, z, vx, vy, vz, m; };  // one particle = 7 numbers together

class SerialNaive : public IEngine {
 public:
  void init(const Particles& p, const Params& prm) override {
    if (!(prm.eps > 0)) throw std::invalid_argument("eps must be > 0");
    prm_ = prm; n_ = p.n; eps2_ = prm.eps * prm.eps;
    b_.resize(n_); a_.assign(3 * size_t(n_), 0);
    for (int i = 0; i < n_; ++i) b_[i] = {p.x[i], p.y[i], p.z[i], p.vx[i], p.vy[i], p.vz[i], p.m[i]};
    accel();
  }
  void step() override {
    const real h = prm_.dt * real(0.5);
    for (int i = 0; i < n_; ++i) {
      b_[i].vx += a_[3 * i] * h; b_[i].vy += a_[3 * i + 1] * h; b_[i].vz += a_[3 * i + 2] * h;
      b_[i].x += b_[i].vx * prm_.dt; b_[i].y += b_[i].vy * prm_.dt; b_[i].z += b_[i].vz * prm_.dt;
    }
    accel();
    for (int i = 0; i < n_; ++i) {
      b_[i].vx += a_[3 * i] * h; b_[i].vy += a_[3 * i + 1] * h; b_[i].vz += a_[3 * i + 2] * h;
    }
  }
  void getState(Particles& o) override {
    o.resize(n_);
    for (int i = 0; i < n_; ++i) {
      o.x[i] = b_[i].x; o.y[i] = b_[i].y; o.z[i] = b_[i].z;
      o.vx[i] = b_[i].vx; o.vy[i] = b_[i].vy; o.vz[i] = b_[i].vz; o.m[i] = b_[i].m;
    }
  }
  std::string name() const override { return "serial_naive"; }
  double flopsPerStep() const override { return kFlopsPerInteraction * double(n_) * double(n_); }
  bool getAccel(std::vector<real>& out) const override {
    out.resize(3 * size_t(n_));
    for (int i = 0; i < n_; ++i) { out[i] = a_[3 * i]; out[n_ + i] = a_[3 * i + 1]; out[2 * n_ + i] = a_[3 * i + 2]; }
    return true;
  }

 private:
  void accel() {
    for (int i = 0; i < n_; ++i) {
      real ax = 0, ay = 0, az = 0;
      for (int j = 0; j < n_; ++j) {  // every pair, no tricks
        real dx = b_[j].x - b_[i].x, dy = b_[j].y - b_[i].y, dz = b_[j].z - b_[i].z;
        real r2 = dx * dx + dy * dy + dz * dz + eps2_;
        real d3 = r2 * std::sqrt(r2);          // r^3
        real f = b_[j].m / d3;                 // a division per pair
        ax += dx * f; ay += dy * f; az += dz * f;
      }
      a_[3 * i] = ax; a_[3 * i + 1] = ay; a_[3 * i + 2] = az;
    }
  }
  Params prm_;
  std::vector<Body> b_;
  std::vector<real> a_;
  int n_ = 0;
  real eps2_ = 0;
};

}  // namespace
std::unique_ptr<IEngine> make_e0() { return std::unique_ptr<IEngine>(new SerialNaive()); }
}  // namespace nbf
