#include "tree/octree.hpp"

#include <algorithm>
#include <cmath>

namespace nbf {
namespace {

const int kMaxDepth = kDouble ? 40 : 22;  // float cannot split cells further than ~23 bits

OctNode makeNode(real cx, real cy, real cz, real half) {
  OctNode n;
  n.cx = cx; n.cy = cy; n.cz = cz; n.half = half;
  n.mass = 0; n.comx = cx; n.comy = cy; n.comz = cz;
  for (int k = 0; k < 8; ++k) n.child[k] = -1;
  n.body = -1;
  return n;
}
inline int octant(const OctNode& n, real x, real y, real z) {
  return (x > n.cx ? 1 : 0) | (y > n.cy ? 2 : 0) | (z > n.cz ? 4 : 0);
}
int newChild(std::vector<OctNode>& pool, int parent, int oct) {
  real h = pool[parent].half * real(0.5);
  OctNode c = makeNode(pool[parent].cx + ((oct & 1) ? h : -h), pool[parent].cy + ((oct & 2) ? h : -h),
                       pool[parent].cz + ((oct & 4) ? h : -h), h);
  pool.push_back(c);
  return int(pool.size()) - 1;
}
inline void setLeaf(OctNode& nd, int b, const real* x, const real* y, const real* z, const real* m) {
  nd.body = b; nd.mass = m[b]; nd.comx = x[b]; nd.comy = y[b]; nd.comz = z[b];
}

// Insert particle b into the subtree whose root is pool[root].
void insertBody(std::vector<OctNode>& pool, int root, int b, const real* x, const real* y,
                const real* z, const real* m) {
  int node = root, depth = 0;
  for (;;) {
    OctNode& nd = pool[node];
    const bool isEmpty = nd.body < 0 && nd.mass == 0 && nd.child[0] == -1 && nd.child[1] == -1 &&
                         nd.child[2] == -1 && nd.child[3] == -1 && nd.child[4] == -1 &&
                         nd.child[5] == -1 && nd.child[6] == -1 && nd.child[7] == -1;
    if (isEmpty) { setLeaf(nd, b, x, y, z, m); return; }
    if (nd.body >= 0) {  // occupied leaf
      if (depth >= kMaxDepth) {  // coincident particles: merge into this leaf
        real M = nd.mass + m[b];
        if (M > 0) {
          nd.comx = (nd.comx * nd.mass + x[b] * m[b]) / M;
          nd.comy = (nd.comy * nd.mass + y[b] * m[b]) / M;
          nd.comz = (nd.comz * nd.mass + z[b] * m[b]) / M;
        }
        nd.mass = M;
        return;
      }
      // turn the leaf into an internal node and push the old particle down
      int old = nd.body;
      nd.body = -1;
      int oo = octant(nd, x[old], y[old], z[old]);
      int c = newChild(pool, node, oo);
      setLeaf(pool[c], old, x, y, z, m);
      pool[node].child[oo] = c;
    }
    OctNode& cur = pool[node];
    int o = octant(cur, x[b], y[b], z[b]);
    if (cur.child[o] < 0) {
      int c = newChild(pool, node, o);
      setLeaf(pool[c], b, x, y, z, m);
      pool[node].child[o] = c;
      return;
    }
    node = pool[node].child[o];
    ++depth;
  }
}

// Post-order centre-of-mass computation (internal nodes only).
void computeCom(std::vector<OctNode>& pool, int node) {
  OctNode& nd = pool[node];
  if (nd.body >= 0) return;
  double M = 0, cx = 0, cy = 0, cz = 0;
  for (int k = 0; k < 8; ++k) {
    int c = nd.child[k];
    if (c < 0) continue;
    computeCom(pool, c);
    const OctNode& ch = pool[c];
    M += ch.mass; cx += double(ch.comx) * ch.mass; cy += double(ch.comy) * ch.mass; cz += double(ch.comz) * ch.mass;
  }
  OctNode& nd2 = pool[node];
  nd2.mass = real(M);
  if (M > 0) { nd2.comx = real(cx / M); nd2.comy = real(cy / M); nd2.comz = real(cz / M); }
}

}  // namespace

void Octree::build(const real* x, const real* y, const real* z, const real* m, int n, bool parallel) {
  nodes_.clear();
  if (n <= 0) return;
  // 1. bounding cube
  real lo[3] = {x[0], y[0], z[0]}, hi[3] = {x[0], y[0], z[0]};
  for (int i = 1; i < n; ++i) {
    lo[0] = std::min(lo[0], x[i]); hi[0] = std::max(hi[0], x[i]);
    lo[1] = std::min(lo[1], y[i]); hi[1] = std::max(hi[1], y[i]);
    lo[2] = std::min(lo[2], z[i]); hi[2] = std::max(hi[2], z[i]);
  }
  real ext = std::max({hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]});
  real half = ext * real(0.5) * real(1.0001) + real(1e-6);
  OctNode root = makeNode((lo[0] + hi[0]) * real(0.5), (lo[1] + hi[1]) * real(0.5), (lo[2] + hi[2]) * real(0.5), half);

  // 2. sort particles into 64 depth-2 cells (counting sort, O(n))
  std::vector<int> cell(n), start(65, 0), order(n);
  std::vector<OctNode> cellNode(64);
  for (int o1 = 0; o1 < 8; ++o1) {
    real h = root.half * real(0.5);
    OctNode l1 = makeNode(root.cx + ((o1 & 1) ? h : -h), root.cy + ((o1 & 2) ? h : -h), root.cz + ((o1 & 4) ? h : -h), h);
    for (int o2 = 0; o2 < 8; ++o2) {
      real h2 = h * real(0.5);
      cellNode[o1 * 8 + o2] = makeNode(l1.cx + ((o2 & 1) ? h2 : -h2), l1.cy + ((o2 & 2) ? h2 : -h2), l1.cz + ((o2 & 4) ? h2 : -h2), h2);
    }
  }
  for (int i = 0; i < n; ++i) {
    int o1 = octant(root, x[i], y[i], z[i]);
    int c = o1 * 8;
    // octant inside level-1 cell: compare against that cell's centre
    const OctNode& c0 = cellNode[c];  // any child of o1: derive l1 centre from children 0 and 7
    const OctNode& c7 = cellNode[c + 7];
    real mx = (c0.cx + c7.cx) * real(0.5), my = (c0.cy + c7.cy) * real(0.5), mz = (c0.cz + c7.cz) * real(0.5);
    int o2 = (x[i] > mx ? 1 : 0) | (y[i] > my ? 2 : 0) | (z[i] > mz ? 4 : 0);
    cell[i] = c + o2;
    ++start[cell[i] + 1];
  }
  for (int k = 0; k < 64; ++k) start[k + 1] += start[k];
  { std::vector<int> fill(start.begin(), start.begin() + 64);
    for (int i = 0; i < n; ++i) order[fill[cell[i]]++] = i; }

  // 3. build the 64 sub-trees (in parallel: each has its own private pool)
  std::vector<std::vector<OctNode>> pools(64);
#pragma omp parallel for schedule(dynamic, 1) if (parallel)
  for (int c = 0; c < 64; ++c) {
    if (start[c + 1] == start[c]) continue;
    pools[c].push_back(cellNode[c]);
    for (int k = start[c]; k < start[c + 1]; ++k) insertBody(pools[c], 0, order[k], x, y, z, m);
    computeCom(pools[c], 0);
  }

  // 4. stitch: node 0 = root, then level-1 nodes, then the pools
  nodes_.push_back(root);
  int l1idx[8];
  for (int o1 = 0; o1 < 8; ++o1) {
    l1idx[o1] = -1;
    bool any = false;
    for (int o2 = 0; o2 < 8; ++o2) any = any || !pools[o1 * 8 + o2].empty();
    if (!any) continue;
    real h = root.half * real(0.5);
    l1idx[o1] = int(nodes_.size());
    nodes_.push_back(makeNode(root.cx + ((o1 & 1) ? h : -h), root.cy + ((o1 & 2) ? h : -h), root.cz + ((o1 & 4) ? h : -h), h));
    nodes_[0].child[o1] = l1idx[o1];
  }
  for (int o1 = 0; o1 < 8; ++o1) {
    if (l1idx[o1] < 0) continue;
    for (int o2 = 0; o2 < 8; ++o2) {
      auto& pool = pools[o1 * 8 + o2];
      if (pool.empty()) continue;
      int off = int(nodes_.size());
      for (auto nd : pool) {
        for (int k = 0; k < 8; ++k) if (nd.child[k] >= 0) nd.child[k] += off;
        nodes_.push_back(nd);
      }
      nodes_[l1idx[o1]].child[o2] = off;
    }
  }
  // 5. centre of mass of the 9 skeleton nodes
  for (int o1 = 0; o1 < 8; ++o1) {
    if (l1idx[o1] < 0) continue;
    OctNode& nd = nodes_[l1idx[o1]];
    double M = 0, cx = 0, cy = 0, cz = 0;
    for (int k = 0; k < 8; ++k) if (nd.child[k] >= 0) {
      const OctNode& ch = nodes_[nd.child[k]];
      M += ch.mass; cx += double(ch.comx) * ch.mass; cy += double(ch.comy) * ch.mass; cz += double(ch.comz) * ch.mass;
    }
    nd.mass = real(M);
    if (M > 0) { nd.comx = real(cx / M); nd.comy = real(cy / M); nd.comz = real(cz / M); }
  }
  { OctNode& nd = nodes_[0];
    double M = 0, cx = 0, cy = 0, cz = 0;
    for (int k = 0; k < 8; ++k) if (nd.child[k] >= 0) {
      const OctNode& ch = nodes_[nd.child[k]];
      M += ch.mass; cx += double(ch.comx) * ch.mass; cy += double(ch.comy) * ch.mass; cz += double(ch.comz) * ch.mass;
    }
    nd.mass = real(M);
    if (M > 0) { nd.comx = real(cx / M); nd.comy = real(cy / M); nd.comz = real(cz / M); } }
}

void Octree::accel(int self, real px, real py, real pz, real theta2, real eps2, real& axo, real& ayo,
                   real& azo, long& count) const {
  real ax = 0, ay = 0, az = 0;
  if (nodes_.empty()) { axo = ayo = azo = 0; return; }
  int stack[8 * 48];  // depth <= 40, up to 7 pending siblings per level
  int sp = 0;
  stack[sp++] = 0;
  while (sp > 0) {
    const OctNode& nd = nodes_[stack[--sp]];
    if (!(nd.mass > 0)) continue;
    const real dx = nd.comx - px, dy = nd.comy - py, dz = nd.comz - pz;
    const real r2 = dx * dx + dy * dy + dz * dz;
    bool use = false;
    if (nd.body >= 0) {
      if (nd.body == self) continue;  // never pull on yourself
      use = true;
    } else {
      const real s = nd.half * 2;
      use = s * s < theta2 * r2;      // "opening angle" test: far enough -> treat as one mass
    }
    if (use) {
      const real inv = real(1) / std::sqrt(r2 + eps2);
      const real f = nd.mass * inv * inv * inv;
      ax += dx * f; ay += dy * f; az += dz * f;
      ++count;
    } else {
      for (int k = 0; k < 8; ++k) if (nd.child[k] >= 0) stack[sp++] = nd.child[k];
    }
  }
  axo = ax; ayo = ay; azo = az;
}

void Octree::boxes(std::vector<float>& out, int maxDepth, int maxBoxes) const {
  out.clear();
  if (nodes_.empty()) return;
  std::vector<std::pair<int, int>> st;  // node, depth
  st.push_back({0, 0});
  while (!st.empty() && int(out.size()) < 4 * maxBoxes) {
    auto [i, d] = st.back(); st.pop_back();
    const OctNode& nd = nodes_[i];
    if (nd.body >= 0 || !(nd.mass > 0)) continue;
    out.push_back(float(nd.cx)); out.push_back(float(nd.cy)); out.push_back(float(nd.cz)); out.push_back(float(nd.half));
    if (d + 1 > maxDepth) continue;
    for (int k = 0; k < 8; ++k) if (nd.child[k] >= 0) st.push_back({nd.child[k], d + 1});
  }
}

}  // namespace nbf
