// E10 barnes_hut_serial / E11 barnes_hut_omp.
// Idea: a far-away group of stars pulls almost like ONE star at its centre of
// mass. A tree groups stars by location; for each target we walk the tree and
// stop descending when cell_size / distance < theta. Work ~ N log N, not N^2.
// E11 parallelises (a) the tree build (64 sub-trees on different threads) and
// (b) the walk (every target is independent, but costs differ -> schedule(runtime)).
#include "engines/soa_engine.hpp"
#include "tree/octree.hpp"

namespace nbf {
namespace {

class BarnesHut : public SoAEngine {
 public:
  explicit BarnesHut(bool par) : par_(par) {}
  std::string name() const override { return par_ ? "barnes_hut_omp" : "barnes_hut_serial"; }
  // actual interactions of the LAST force evaluation (not N^2!)
  double flopsPerStep() const override { return kFlopsPerInteraction * double(lastInter_); }
  bool treeBoxes(std::vector<float>& out, int maxDepth, int maxBoxes) const override {
    tree_.boxes(out, maxDepth, maxBoxes);
    return true;
  }
 protected:
  bool serial() const override { return !par_; }
  void computeAccel() override {
    tree_.build(p_.x.data(), p_.y.data(), p_.z.data(), p_.m.data(), n_, par_);
    const real theta2 = prm_.theta * prm_.theta;
    long total = 0;
    if (par_) {
#pragma omp parallel for schedule(runtime) reduction(+ : total)
      for (int i = 0; i < n_; ++i)
        tree_.accel(i, p_.x[i], p_.y[i], p_.z[i], theta2, eps2_, ax_[i], ay_[i], az_[i], total);
    } else {
      for (int i = 0; i < n_; ++i)
        tree_.accel(i, p_.x[i], p_.y[i], p_.z[i], theta2, eps2_, ax_[i], ay_[i], az_[i], total);
    }
    lastInter_ = total;
  }
 private:
  bool par_;
  Octree tree_;
  long lastInter_ = 0;
};

}  // namespace
std::unique_ptr<IEngine> make_e10() { return std::unique_ptr<IEngine>(new BarnesHut(false)); }
std::unique_ptr<IEngine> make_e11() { return std::unique_ptr<IEngine>(new BarnesHut(true)); }
}  // namespace nbf
