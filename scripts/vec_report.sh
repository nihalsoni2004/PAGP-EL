#!/usr/bin/env bash
# Saves the compiler's auto-vectorisation report for the kernels (used in the SIMD study).
cd "$(dirname "$0")/.."
mkdir -p results
OUT=results/vec_report.txt
{
  echo "# g++ $(g++ -dumpfullversion) -O3 -march=native -fopenmp -fopt-info-vec-all"
  echo "# Lines about src/engines/kernels.hpp tell whether the inner j loops were vectorised."
  g++ -std=c++17 -O3 -march=native -fopenmp -Isrc -fopt-info-vec-all -c src/engines/e2_e3_e4_omp.cpp -o /dev/null 2>&1 \
    | grep -E "kernels.hpp|e2_e3_e4_omp.cpp" | grep -E "vectorized|not vectorized|missed" | sort -u
} > "$OUT"
echo "wrote $OUT ($(wc -l < $OUT) lines)"
grep -E "loop vectorized|vectorized: loop" "$OUT" | head -5 || true
