// E1 serial_opt -- Structure-of-Arrays, hoisted loads, one rsqrt-style
// 1/sqrt instead of sqrt + division per term, compiled with -O3 -march=native.
// Still ONE thread and still every pair (no Newton's 3rd law: that would make
// the loop impossible to parallelise without write conflicts).
#include "engines/kernels.hpp"
#include "engines/soa_engine.hpp"

namespace nbf {
namespace {
class SerialOpt : public SoAEngine {
 public:
  std::string name() const override { return "serial_opt"; }
 protected:
  bool serial() const override { return true; }
  void computeAccel() override {
    accumulate_scalar(p_.x.data(), p_.y.data(), p_.z.data(), ax_.data(), ay_.data(), az_.data(), 0,
                      n_, p_.x.data(), p_.y.data(), p_.z.data(), p_.m.data(), 0, n_, eps2_);
  }
};
}  // namespace
std::unique_ptr<IEngine> make_e1() { return std::unique_ptr<IEngine>(new SerialOpt()); }
}  // namespace nbf
