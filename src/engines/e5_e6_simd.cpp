// E5 omp_simd_avx2 : hand-written AVX2/FMA kernel (8 floats per instruction)
// E6 omp_tiled     : same kernel + cache blocking (tiles of source particles)
#include "engines/kernels.hpp"
#include "engines/soa_engine.hpp"

namespace nbf {
#ifdef NBF_HAVE_AVX2
namespace {

class OmpAvx2 : public SoAEngine {
 public:
  std::string name() const override { return "omp_simd_avx2"; }
 protected:
  void computeAccel() override {
    const real *x = p_.x.data(), *y = p_.y.data(), *z = p_.z.data(), *m = p_.m.data();
    real *ax = ax_.data(), *ay = ay_.data(), *az = az_.data();
    const int B = 64, nb = (n_ + B - 1) / B;  // blocks of 64 targets = 8 AVX registers
#pragma omp parallel for schedule(runtime)
    for (int b = 0; b < nb; ++b) {
      int ib = b * B, ie = ib + B < n_ ? ib + B : n_;
      accumulate_avx2(x, y, z, ax, ay, az, ib, ie, x, y, z, m, 0, n_, eps2_);
    }
  }
};

// Cache blocking: for a block of `iblock` targets we sweep the sources tile by
// tile (`tile` particles = tile*16 bytes). A tile stays in L1/L2 while all
// targets of the block use it, instead of streaming all N sources per target.
class OmpTiled : public SoAEngine {
 public:
  std::string name() const override { return "omp_tiled"; }
 protected:
  void computeAccel() override {
    const real *x = p_.x.data(), *y = p_.y.data(), *z = p_.z.data(), *m = p_.m.data();
    real *ax = ax_.data(), *ay = ay_.data(), *az = az_.data();
    const int IB = prm_.iblock < 8 ? 8 : prm_.iblock;
    const int T = prm_.tile < 1 ? 1 : prm_.tile;
    const int nb = (n_ + IB - 1) / IB;
#pragma omp parallel for schedule(runtime)
    for (int b = 0; b < nb; ++b) {
      int ib = b * IB, ie = ib + IB < n_ ? ib + IB : n_;
      for (int jb = 0; jb < n_; jb += T) {
        int je = jb + T < n_ ? jb + T : n_;
        accumulate_avx2(x, y, z, ax, ay, az, ib, ie, x, y, z, m, jb, je, eps2_);
      }
    }
  }
};

}  // namespace
std::unique_ptr<IEngine> make_e5() { return std::unique_ptr<IEngine>(new OmpAvx2()); }
std::unique_ptr<IEngine> make_e6() { return std::unique_ptr<IEngine>(new OmpTiled()); }
#else
std::unique_ptr<IEngine> make_e5() { return nullptr; }  // built without AVX2
std::unique_ptr<IEngine> make_e6() { return nullptr; }
#endif
}  // namespace nbf
