# ATTRIBUTION AND HONESTY STATEMENT

## What is original in this repository
All source code under `src/`, `tests/`, `scripts/`, `web/`, `python/`, `bench/` was written for this project, including the minimal
HTTP/WebSocket layer (`src/server/server.cpp`), the SHA-1/base64 routines, the octree, the MPI engines and the test framework.
No third-party source code is copied into the repository and no third-party library is required at run time (OpenMP, MPI, CMake,
Matplotlib/NumPy, Numba and FFmpeg are tools you install separately).

## Ideas and algorithms from the literature (cited in docs/REPORT.template.md)
* Softened direct-summation gravity and leapfrog integration: standard textbook methods.
* Plummer sphere sampling: Aarseth, Henon & Wielen (1974).
* Barnes-Hut tree algorithm: Barnes & Hut (1986).
* The 20-flops-per-interaction convention and the shared-memory-tile GPU kernel idea: Nyland, Harris & Prins, GPU Gems 3 ch. 31 (2007).
* Roofline model: Williams, Waterman & Patterson (2009). Amdahl (1967), Gustafson (1988).

## AI assistance disclosure
This project was generated with the help of an AI assistant (Claude, by Anthropic) working from the project specification.
**Check your university's policy on AI assistance and add the required declaration to your submission.** You are expected to
read, run and understand every file (docs/THEORY.md and docs/VIVA_QA.md exist for that purpose); you can defend only what you understand.

## What was and was not measured
* The code was compiled and all tests (float, double, MPI with 1/2/4 ranks, WebSocket smoke test) were run during development on a
  single-core Linux sandbox. That environment **cannot produce valid performance numbers for your laptop**, so none are included.
* All performance figures, tables and conclusions in `docs/RESULTS.md` and `docs/REPORT.md` are generated from CSV files that
  **you** produce with `make bench` on your own machine. Anything not run is printed as **NOT MEASURED**.
* Results are never fabricated, estimated silently or copied from other machines. The only estimate anywhere is the live demo's
  speedup when N is too large for the baseline panel; the screen labels it "(estimated)".
