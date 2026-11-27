// Roofline ingredient (b): memory bandwidth, STREAM "triad": a[i] = b[i] + s*c[i].
// Moves 12 bytes per element (read b, read c, write a) -> uses float arrays much larger than the caches.
// Usage: bench_stream [threads]   prints:  stream_triad,<threads>,<GB/s>
#include <omp.h>
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <vector>

int main(int argc, char** argv) {
  int threads = argc > 1 ? std::atoi(argv[1]) : 1;
  omp_set_num_threads(threads);
  const size_t N = 32u * 1024 * 1024;  // 128 MB per array
  std::vector<float> a(N), b(N), c(N);
#pragma omp parallel for schedule(static)  // first touch by the threads that use the data
  for (size_t i = 0; i < N; ++i) { a[i] = 0; b[i] = 1.f; c[i] = 2.f; }
  double best = 0;
  for (int rep = 0; rep < 8; ++rep) {
    auto t0 = std::chrono::steady_clock::now();
#pragma omp parallel for schedule(static)
    for (size_t i = 0; i < N; ++i) a[i] = b[i] + 3.0f * c[i];
    double s = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    best = std::max(best, 12.0 * N / s * 1e-9);
  }
  std::printf("stream_triad,%d,%.2f\n", threads, best);
  if (a[N / 2] < 0) std::printf("?");
  return 0;
}
