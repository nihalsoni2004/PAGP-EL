// E2 omp_static, E3 omp_sched, E4 omp_simd_auto: three flavours of the same
// "one thread per group of targets" parallelisation.
//   E2: schedule(static)             -> fixed equal slices, zero overhead
//   E3: schedule(runtime)            -> --sched static|dynamic|guided, --chunk C
//   E4: static + #pragma omp simd    -> compiler vectorises the inner j loop
// Each thread writes only its own targets, so there are NO race conditions.
#include "engines/kernels.hpp"
#include "engines/soa_engine.hpp"

namespace nbf {
namespace {

class OmpStatic : public SoAEngine {
 public:
  std::string name() const override { return "omp_static"; }
 protected:
  void computeAccel() override {
    const real *x = p_.x.data(), *y = p_.y.data(), *z = p_.z.data(), *m = p_.m.data();
    real *ax = ax_.data(), *ay = ay_.data(), *az = az_.data();
#pragma omp parallel for schedule(static)
    for (int i = 0; i < n_; ++i)
      accumulate_scalar(x, y, z, ax, ay, az, i, i + 1, x, y, z, m, 0, n_, eps2_);
  }
};

class OmpSched : public SoAEngine {
 public:
  std::string name() const override { return "omp_sched"; }
 protected:
  void computeAccel() override {
    const real *x = p_.x.data(), *y = p_.y.data(), *z = p_.z.data(), *m = p_.m.data();
    real *ax = ax_.data(), *ay = ay_.data(), *az = az_.data();
#pragma omp parallel for schedule(runtime)
    for (int i = 0; i < n_; ++i)
      accumulate_scalar(x, y, z, ax, ay, az, i, i + 1, x, y, z, m, 0, n_, eps2_);
  }
};

class OmpSimdAuto : public SoAEngine {
 public:
  std::string name() const override { return "omp_simd_auto"; }
 protected:
  void computeAccel() override {
    const real *x = p_.x.data(), *y = p_.y.data(), *z = p_.z.data(), *m = p_.m.data();
    real *ax = ax_.data(), *ay = ay_.data(), *az = az_.data();
#pragma omp parallel for schedule(static)
    for (int i = 0; i < n_; ++i)
      accumulate_ompsimd(x, y, z, ax, ay, az, i, i + 1, x, y, z, m, 0, n_, eps2_);
  }
};

}  // namespace
std::unique_ptr<IEngine> make_e2() { return std::unique_ptr<IEngine>(new OmpStatic()); }
std::unique_ptr<IEngine> make_e3() { return std::unique_ptr<IEngine>(new OmpSched()); }
std::unique_ptr<IEngine> make_e4() { return std::unique_ptr<IEngine>(new OmpSimdAuto()); }
}  // namespace nbf
