// Base class for engines that keep Structure-of-Arrays data and use leapfrog.
// A subclass only implements computeAccel() (the expensive part).
#pragma once
#include <omp.h>
#include <stdexcept>
#include "engines/engine.hpp"

namespace nbf {

class SoAEngine : public IEngine {
 public:
  void init(const Particles& p, const Params& prm) override {
    if (!(prm.eps > 0)) throw std::invalid_argument("eps must be > 0");
    prm_ = prm; p_ = p; n_ = p.n; eps2_ = prm.eps * prm.eps;
    threads_ = serial() ? 1 : (prm.threads < 1 ? 1 : prm.threads);
    omp_set_num_threads(threads_);
    applySchedule();
    ax_.assign(n_, 0); ay_.assign(n_, 0); az_.assign(n_, 0);
    onInit();
    zeroAccel();
    computeAccel();
  }
  // Leapfrog "kick-drift-kick": v += a dt/2 ; x += v dt ; recompute a ; v += a dt/2
  void step() override {
    const real h = prm_.dt * real(0.5), dt = prm_.dt;
#pragma omp parallel for simd schedule(static) if (threads_ > 1)
    for (int i = 0; i < n_; ++i) {
      p_.vx[i] += ax_[i] * h; p_.vy[i] += ay_[i] * h; p_.vz[i] += az_[i] * h;
      p_.x[i] += p_.vx[i] * dt; p_.y[i] += p_.vy[i] * dt; p_.z[i] += p_.vz[i] * dt;
    }
    zeroAccel();
    computeAccel();
#pragma omp parallel for simd schedule(static) if (threads_ > 1)
    for (int i = 0; i < n_; ++i) {
      p_.vx[i] += ax_[i] * h; p_.vy[i] += ay_[i] * h; p_.vz[i] += az_[i] * h;
    }
  }
  void getState(Particles& out) override { out = p_; }
  double flopsPerStep() const override { return kFlopsPerInteraction * double(n_) * double(n_); }
  bool getAccel(std::vector<real>& out) const override {
    out.resize(3 * size_t(n_));
    for (int i = 0; i < n_; ++i) { out[i] = ax_[i]; out[n_ + i] = ay_[i]; out[2 * n_ + i] = az_[i]; }
    return true;
  }

 protected:
  virtual void computeAccel() = 0;  // must ADD into ax_/ay_/az_ (already zeroed)
  virtual void onInit() {}
  virtual bool serial() const { return false; }
  void zeroAccel() {
    for (int i = 0; i < n_; ++i) ax_[i] = ay_[i] = az_[i] = 0;
  }
  // Selects the schedule used by `schedule(runtime)` loops.
  void applySchedule() {
    omp_sched_t k = omp_sched_static;
    if (prm_.sched == "dynamic") k = omp_sched_dynamic;
    else if (prm_.sched == "guided") k = omp_sched_guided;
    omp_set_schedule(k, prm_.sched == "static" ? 0 : prm_.chunk);
  }

  Params prm_;
  Particles p_;
  avec<real> ax_, ay_, az_;
  int n_ = 0, threads_ = 1;
  real eps2_ = 0;
};

}  // namespace nbf
