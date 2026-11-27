// E7 mpi_allgather, E8 mpi_ring_overlap, E9 hybrid_mpi_omp.
//
// All three split the particles by index: rank r owns a block of targets.
//  * allgather: after every drift all ranks exchange positions with one
//    blocking collective (MPI_Allgatherv), then compute their targets.
//  * ring: blocks of particles travel around a ring. While we compute with
//    the block we hold, the next block is already in flight (MPI_Isend/Irecv):
//    communication is OVERLAPPED with computation.
//  * hybrid (E9): either of the above, but each rank also runs OpenMP threads.
#include <omp.h>
#include <stdexcept>
#include "engines/engine.hpp"
#ifdef NBF_MPI
#include "core/timer.hpp"
#include "engines/kernels.hpp"
#include "mpi/comm.hpp"

namespace nbf {
namespace {

class MpiEngine : public IEngine {
 public:
  // which: 7 = allgather (1 thread), 8 = ring (1 thread), 9 = hybrid (threads, --comm)
  explicit MpiEngine(int which) : which_(which) {}
  std::string name() const override {
    return which_ == 7 ? "mpi_allgather" : which_ == 8 ? "mpi_ring_overlap" : "hybrid_mpi_omp";
  }
  void init(const Particles& p, const Params& prm) override {
    if (!(prm.eps > 0)) throw std::invalid_argument("eps must be > 0");
    prm_ = prm; n_ = p.n; eps2_ = prm.eps * prm.eps;
    ring_ = which_ == 8 || (which_ == 9 && prm.comm != "allgather");
    threads_ = which_ == 9 ? (prm.threads < 1 ? 1 : prm.threads) : 1;
    omp_set_num_threads(threads_);
    part_.make(n_, MPI_COMM_WORLD);
    const int c = part_.cnt(), lo = part_.lo();
    auto cut = [&](const avec<real>& s, avec<real>& d) { d.assign(s.begin() + lo, s.begin() + lo + c); };
    cut(p.x, x_); cut(p.y, y_); cut(p.z, z_); cut(p.vx, vx_); cut(p.vy, vy_); cut(p.vz, vz_); cut(p.m, m_);
    ax_.assign(c, 0); ay_.assign(c, 0); az_.assign(c, 0);
    gx_ = p.x; gy_ = p.y; gz_ = p.z; gm_ = p.m;  // replicated copy (allgather mode)
    int B = 0;
    for (int k : part_.counts) B = k > B ? k : B;
    buf_[0].assign(4 * size_t(B) + 4, 0); buf_[1].assign(4 * size_t(B) + 4, 0);
    comm_ = 0;
    accel();
  }
  void step() override {
    const real h = prm_.dt * real(0.5), dt = prm_.dt;
    const int c = part_.cnt();
#pragma omp parallel for schedule(static) if (threads_ > 1)
    for (int i = 0; i < c; ++i) {
      vx_[i] += ax_[i] * h; vy_[i] += ay_[i] * h; vz_[i] += az_[i] * h;
      x_[i] += vx_[i] * dt; y_[i] += vy_[i] * dt; z_[i] += vz_[i] * dt;
    }
    accel();
#pragma omp parallel for schedule(static) if (threads_ > 1)
    for (int i = 0; i < c; ++i) { vx_[i] += ax_[i] * h; vy_[i] += ay_[i] * h; vz_[i] += az_[i] * h; }
  }
  // Collective: all ranks must call. Every rank receives the full state.
  void getState(Particles& o) override {
    o.resize(n_);
    gather(x_, o.x); gather(y_, o.y); gather(z_, o.z);
    gather(vx_, o.vx); gather(vy_, o.vy); gather(vz_, o.vz); gather(m_, o.m);
  }
  double flopsPerStep() const override { return kFlopsPerInteraction * double(n_) * double(n_); }
  double commSeconds() const override { return comm_; }
  bool getAccel(std::vector<real>& out) const override {
    out.assign(3 * size_t(n_), 0);
    const int c = part_.cnt(), lo = part_.lo();
    for (int i = 0; i < c; ++i) { out[lo + i] = ax_[i]; out[n_ + lo + i] = ay_[i]; out[2 * n_ + lo + i] = az_[i]; }
    MPI_Allreduce(MPI_IN_PLACE, out.data(), int(out.size()), mpiReal(), MPI_SUM, MPI_COMM_WORLD);
    return true;
  }

 private:
  void gather(const avec<real>& mine, avec<real>& all) {
    all.assign(n_, 0);
    MPI_Allgatherv(mine.data(), part_.cnt(), mpiReal(), all.data(), part_.counts.data(), part_.displs.data(), mpiReal(), MPI_COMM_WORLD);
  }
  // acceleration of targets [ib,ie) from sources [0,cnt) stored at s (x|y|z|m, each cnt long)
  void computeBlock(int ib, int ie, const real* sx, const real* sy, const real* sz, const real* sm, int cnt) {
    const int B = 64, nb = (ie - ib + B - 1) / B;
#pragma omp parallel for schedule(static) if (threads_ > 1)
    for (int b = 0; b < nb; ++b) {
      int b0 = ib + b * B, b1 = b0 + B < ie ? b0 + B : ie;
      accumulate_best(x_.data(), y_.data(), z_.data(), ax_.data(), ay_.data(), az_.data(), b0, b1, sx, sy, sz, sm, 0, cnt, eps2_);
    }
  }
  void accel() {
    const int c = part_.cnt(), lo = part_.lo(), P = part_.size, me = part_.rank;
    for (int i = 0; i < c; ++i) ax_[i] = ay_[i] = az_[i] = 0;
    if (!ring_) {
      // --- blocking collective ---
      for (int i = 0; i < c; ++i) { gx_[lo + i] = x_[i]; gy_[lo + i] = y_[i]; gz_[lo + i] = z_[i]; }
      double t0 = wallTime();
      MPI_Allgatherv(MPI_IN_PLACE, 0, mpiReal(), gx_.data(), part_.counts.data(), part_.displs.data(), mpiReal(), MPI_COMM_WORLD);
      MPI_Allgatherv(MPI_IN_PLACE, 0, mpiReal(), gy_.data(), part_.counts.data(), part_.displs.data(), mpiReal(), MPI_COMM_WORLD);
      MPI_Allgatherv(MPI_IN_PLACE, 0, mpiReal(), gz_.data(), part_.counts.data(), part_.displs.data(), mpiReal(), MPI_COMM_WORLD);
      comm_ += wallTime() - t0;
      computeBlock(0, c, gx_.data(), gy_.data(), gz_.data(), gm_.data(), n_);
      return;
    }
    // --- ring with overlap ---
    // buffer layout for a block of k particles: [x(k) y(k) z(k) m(k)]
    real* cur = buf_[0].data();
    for (int i = 0; i < c; ++i) { cur[i] = x_[i]; cur[c + i] = y_[i]; cur[2 * c + i] = z_[i]; cur[3 * c + i] = m_[i]; }
    const int right = (me + 1) % P, left = (me + P - 1) % P;
    for (int s = 0; s < P; ++s) {
      real* nxt = buf_[(s + 1) & 1].data();
      cur = buf_[s & 1].data();
      const int curCnt = part_.counts[(me - s + P) % P];
      const int nxtCnt = part_.counts[(me - s - 1 + 2 * P) % P];
      MPI_Request req[2];
      int nreq = 0;
      if (s < P - 1) {  // start moving the next block while we compute with this one
        MPI_Irecv(nxt, 4 * nxtCnt, mpiReal(), left, s, MPI_COMM_WORLD, &req[nreq++]);
        MPI_Isend(cur, 4 * curCnt, mpiReal(), right, s, MPI_COMM_WORLD, &req[nreq++]);
      }
      // compute in 4 pieces and poke MPI between pieces so the transfer progresses
      const int pieces = 4;
      for (int k = 0; k < pieces; ++k) {
        int ib = int(int64_t(c) * k / pieces), ie = int(int64_t(c) * (k + 1) / pieces);
        computeBlock(ib, ie, cur, cur + curCnt, cur + 2 * curCnt, cur + 3 * curCnt, curCnt);
        if (nreq) { int flag; double t0 = wallTime(); MPI_Testall(nreq, req, &flag, MPI_STATUSES_IGNORE); comm_ += wallTime() - t0; }
      }
      if (nreq) { double t0 = wallTime(); MPI_Waitall(nreq, req, MPI_STATUSES_IGNORE); comm_ += wallTime() - t0; }
    }
  }

  int which_;
  bool ring_ = false;
  Params prm_;
  Partition part_;
  int n_ = 0, threads_ = 1;
  real eps2_ = 0;
  avec<real> x_, y_, z_, vx_, vy_, vz_, m_, ax_, ay_, az_;
  avec<real> gx_, gy_, gz_, gm_;
  avec<real> buf_[2];
  double comm_ = 0;
};

}  // namespace
std::unique_ptr<IEngine> make_mpi_engine(int which) { return std::unique_ptr<IEngine>(new MpiEngine(which)); }
}  // namespace nbf
#else
namespace nbf {
std::unique_ptr<IEngine> make_mpi_engine(int) { return nullptr; }  // built without MPI
}  // namespace nbf
#endif
