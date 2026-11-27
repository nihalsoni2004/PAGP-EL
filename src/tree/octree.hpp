// Octree for Barnes-Hut. Nodes live in one flat array (cache friendly, easy to
// build in parallel: each of 64 top-level cells builds its own sub-array).
#pragma once
#include <cstdint>
#include <vector>
#include "core/types.hpp"

namespace nbf {

struct OctNode {
  real cx, cy, cz, half;       // cube centre and half side length
  real mass, comx, comy, comz; // total mass and centre of mass
  int32_t child[8];            // -1 = empty
  int32_t body;                // >=0: leaf holding this particle; -1: internal
};

class Octree {
 public:
  // parallel=true: the 64 depth-2 cells are built by different threads.
  void build(const real* x, const real* y, const real* z, const real* m, int n, bool parallel);
  // Acceleration on particle `self` at (px,py,pz). Adds the number of
  // interactions performed to `count`.
  void accel(int self, real px, real py, real pz, real theta2, real eps2, real& ax, real& ay,
             real& az, long& count) const;
  // Boxes (cx,cy,cz,half) of internal nodes down to maxDepth, for the demo.
  void boxes(std::vector<float>& out, int maxDepth, int maxBoxes) const;
  size_t nodeCount() const { return nodes_.size(); }

 private:
  std::vector<OctNode> nodes_;
};

}  // namespace nbf
