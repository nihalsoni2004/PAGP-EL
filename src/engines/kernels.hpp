// Force kernels shared by many engines.
//
// Every kernel ADDS to ax/ay/az the acceleration that sources [jb,je) exert on
// targets [ib,ie). "Adding" lets us call it several times (tiles, ring blocks).
// Targets and sources are different pointers so that MPI engines can use a
// received block of remote particles as the source.
#pragma once
#include <cmath>
#include "core/types.hpp"
#if defined(__SSE__) || defined(__x86_64__)
#include <immintrin.h>
#endif
#if defined(__AVX2__) && defined(__FMA__)
#define NBF_HAVE_AVX2 1
#endif

namespace nbf {

// "rsqrt-style" 1/sqrt(x): the CPU has a fast hardware estimate (rsqrtss, ~12 bits).
// One Newton-Raphson step y*(1.5 - 0.5*x*y*y) brings it to ~23 bits, about float
// precision. This is much cheaper than a sqrt followed by a division.
inline float inv_sqrt(float x) {
#if defined(__SSE__) || defined(__x86_64__)
  float y = _mm_cvtss_f32(_mm_rsqrt_ss(_mm_set_ss(x)));
  return y * (1.5f - 0.5f * x * y * y);
#else
  return 1.0f / std::sqrt(x);
#endif
}
inline double inv_sqrt(double x) { return 1.0 / std::sqrt(x); }  // keep full double accuracy

// Plain scalar loop. No branch inside the j loop: the self-pair (dx=dy=dz=0)
// simply contributes 0 because of the softening eps2 > 0.
inline void accumulate_scalar(const real* tx, const real* ty, const real* tz, real* ax, real* ay,
                              real* az, int ib, int ie, const real* sx, const real* sy,
                              const real* sz, const real* sm, int jb, int je, real eps2) {
  for (int i = ib; i < ie; ++i) {
    const real xi = tx[i], yi = ty[i], zi = tz[i];
    real axi = 0, ayi = 0, azi = 0;
    for (int j = jb; j < je; ++j) {
      const real dx = sx[j] - xi, dy = sy[j] - yi, dz = sz[j] - zi;
      const real r2 = dx * dx + dy * dy + dz * dz + eps2;
      const real inv = inv_sqrt(r2);
      const real s = sm[j] * inv * inv * inv;
      axi += dx * s; ayi += dy * s; azi += dz * s;
    }
    ax[i] += axi; ay[i] += ayi; az[i] += azi;
  }
}

// Same loop, but we TELL the compiler the j iterations are independent and the
// sum may be reordered (#pragma omp simd reduction) so it can use vector units.
inline void accumulate_ompsimd(const real* tx, const real* ty, const real* tz, real* ax, real* ay,
                               real* az, int ib, int ie, const real* sx, const real* sy,
                               const real* sz, const real* sm, int jb, int je, real eps2) {
  for (int i = ib; i < ie; ++i) {
    const real xi = tx[i], yi = ty[i], zi = tz[i];
    real axi = 0, ayi = 0, azi = 0;
#pragma omp simd reduction(+ : axi, ayi, azi)
    for (int j = jb; j < je; ++j) {
      const real dx = sx[j] - xi, dy = sy[j] - yi, dz = sz[j] - zi;
      const real r2 = dx * dx + dy * dy + dz * dz + eps2;
      const real inv = real(1) / std::sqrt(r2);
      const real s = sm[j] * inv * inv * inv;
      axi += dx * s; ayi += dy * s; azi += dz * s;
    }
    ax[i] += axi; ay[i] += ayi; az[i] += azi;
  }
}

#ifdef NBF_HAVE_AVX2
template <class T> struct Simd;
template <> struct Simd<float> {  // 8 floats per 256-bit register
  using V = __m256;
  static constexpr int W = 8;
  static V zero() { return _mm256_setzero_ps(); }
  static V set1(float a) { return _mm256_set1_ps(a); }
  static V loadu(const float* p) { return _mm256_loadu_ps(p); }
  static void storeu(float* p, V v) { _mm256_storeu_ps(p, v); }
  static V bcast(const float* p) { return _mm256_broadcast_ss(p); }
  static V add(V a, V b) { return _mm256_add_ps(a, b); }
  static V sub(V a, V b) { return _mm256_sub_ps(a, b); }
  static V mul(V a, V b) { return _mm256_mul_ps(a, b); }
  static V fmadd(V a, V b, V c) { return _mm256_fmadd_ps(a, b, c); }  // a*b+c
  // 1/sqrt(x): hardware estimate (12 bits) + one Newton-Raphson step (~23 bits)
  static V rsqrt(V x) {
    V y = _mm256_rsqrt_ps(x);
    V t = _mm256_fnmadd_ps(mul(set1(0.5f), x), mul(y, y), set1(1.5f));
    return mul(y, t);
  }
};
template <> struct Simd<double> {  // 4 doubles per register
  using V = __m256d;
  static constexpr int W = 4;
  static V zero() { return _mm256_setzero_pd(); }
  static V set1(double a) { return _mm256_set1_pd(a); }
  static V loadu(const double* p) { return _mm256_loadu_pd(p); }
  static void storeu(double* p, V v) { _mm256_storeu_pd(p, v); }
  static V bcast(const double* p) { return _mm256_broadcast_sd(p); }
  static V add(V a, V b) { return _mm256_add_pd(a, b); }
  static V sub(V a, V b) { return _mm256_sub_pd(a, b); }
  static V mul(V a, V b) { return _mm256_mul_pd(a, b); }
  static V fmadd(V a, V b, V c) { return _mm256_fmadd_pd(a, b, c); }
  static V rsqrt(V x) { return _mm256_div_pd(set1(1.0), _mm256_sqrt_pd(x)); }
};

// Hand-written vector kernel. One register holds W DIFFERENT targets i; we loop
// over all sources j and broadcast each source to all lanes. Advantage: no
// horizontal sum is needed at the end. Leftover targets (n % W) use the scalar loop.
inline void accumulate_avx2(const real* tx, const real* ty, const real* tz, real* ax, real* ay,
                            real* az, int ib, int ie, const real* sx, const real* sy,
                            const real* sz, const real* sm, int jb, int je, real eps2) {
  using S = Simd<real>;
  const S::V veps2 = S::set1(eps2);
  int i = ib;
  for (; i + S::W <= ie; i += S::W) {
    const S::V xi = S::loadu(tx + i), yi = S::loadu(ty + i), zi = S::loadu(tz + i);
    S::V axv = S::zero(), ayv = S::zero(), azv = S::zero();
    for (int j = jb; j < je; ++j) {
      const S::V dx = S::sub(S::bcast(sx + j), xi);
      const S::V dy = S::sub(S::bcast(sy + j), yi);
      const S::V dz = S::sub(S::bcast(sz + j), zi);
      const S::V r2 = S::fmadd(dz, dz, S::fmadd(dy, dy, S::fmadd(dx, dx, veps2)));
      const S::V inv = S::rsqrt(r2);
      const S::V s = S::mul(S::bcast(sm + j), S::mul(inv, S::mul(inv, inv)));
      axv = S::fmadd(dx, s, axv); ayv = S::fmadd(dy, s, ayv); azv = S::fmadd(dz, s, azv);
    }
    S::storeu(ax + i, S::add(S::loadu(ax + i), axv));
    S::storeu(ay + i, S::add(S::loadu(ay + i), ayv));
    S::storeu(az + i, S::add(S::loadu(az + i), azv));
  }
  if (i < ie) accumulate_scalar(tx, ty, tz, ax, ay, az, i, ie, sx, sy, sz, sm, jb, je, eps2);
}
#endif

// Best kernel available in this build (used by MPI / hybrid engines).
inline void accumulate_best(const real* tx, const real* ty, const real* tz, real* ax, real* ay,
                            real* az, int ib, int ie, const real* sx, const real* sy,
                            const real* sz, const real* sm, int jb, int je, real eps2) {
#ifdef NBF_HAVE_AVX2
  accumulate_avx2(tx, ty, tz, ax, ay, az, ib, ie, sx, sy, sz, sm, jb, je, eps2);
#else
  accumulate_ompsimd(tx, ty, tz, ax, ay, az, ib, ie, sx, sy, sz, sm, jb, je, eps2);
#endif
}

}  // namespace nbf
