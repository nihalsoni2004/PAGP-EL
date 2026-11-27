// Basic types shared by every engine.
// `real` is float by default (fast, half the memory traffic) and double when
// the project is configured with -DUSE_DOUBLE=ON (used for validation).
#pragma once
#include <cstddef>
#include <cstdint>
#include <cstdlib>
#include <new>
#include <string>
#include <vector>

namespace nbf {

#ifdef NBF_DOUBLE
using real = double;
constexpr bool kDouble = true;
#else
using real = float;
constexpr bool kDouble = false;
#endif

// FLOP counting convention used everywhere in this project:
// ONE pairwise interaction = 20 floating point operations.
constexpr double kFlopsPerInteraction = 20.0;

// Allocator that returns memory aligned to `Align` bytes (std::aligned_alloc).
// Aligned arrays let the CPU load a whole SIMD register without crossing a
// cache line, which is what the AVX2 engine wants.
template <class T, std::size_t Align = 64>
struct AlignedAllocator {
  using value_type = T;
  AlignedAllocator() = default;
  template <class U>
  AlignedAllocator(const AlignedAllocator<U, Align>&) {}
  template <class U>
  struct rebind { using other = AlignedAllocator<U, Align>; };
  T* allocate(std::size_t n) {
    std::size_t bytes = ((n * sizeof(T) + Align - 1) / Align) * Align;
    if (bytes == 0) bytes = Align;  // aligned_alloc must not get size 0
    void* p = std::aligned_alloc(Align, bytes);
    if (!p) throw std::bad_alloc();
    return static_cast<T*>(p);
  }
  void deallocate(T* p, std::size_t) noexcept { std::free(p); }
};
template <class T, class U, std::size_t A>
bool operator==(const AlignedAllocator<T, A>&, const AlignedAllocator<U, A>&) { return true; }
template <class T, class U, std::size_t A>
bool operator!=(const AlignedAllocator<T, A>&, const AlignedAllocator<U, A>&) { return false; }

template <class T>
using avec = std::vector<T, AlignedAllocator<T, 64>>;

// Structure-of-Arrays particle set: all x together, all y together, ...
// This is the layout the fast engines use (see docs/THEORY.md, "bookshelf").
struct Particles {
  int n = 0;
  avec<real> x, y, z, vx, vy, vz, m;
  void resize(int count) {
    n = count;
    x.assign(count, 0); y.assign(count, 0); z.assign(count, 0);
    vx.assign(count, 0); vy.assign(count, 0); vz.assign(count, 0);
    m.assign(count, 0);
  }
};

// Simulation parameters (all engines read the ones they need).
struct Params {
  real dt = real(0.01);     // fixed timestep
  real eps = real(0.05);    // Plummer softening length (must be > 0)
  real theta = real(0.5);   // Barnes-Hut opening angle
  int threads = 1;          // OpenMP threads
  int tile = 1024;          // E6: number of source particles per cache tile
  int iblock = 128;         // E6: number of target particles per block
  std::string sched = "static";  // static | dynamic | guided (runtime schedule)
  int chunk = 64;                // chunk size for dynamic/guided
  std::string comm = "ring";     // E9: allgather | ring
};

}  // namespace nbf
