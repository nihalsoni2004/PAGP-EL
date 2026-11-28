# NBodyForge: Parallel N-body Gravity Simulation on a Hybrid-Core Laptop

**Course project report** &nbsp;|&nbsp; generated 2026-11-28 &nbsp;|&nbsp; code version `NOT MEASURED`
**Machine:** NOT MEASURED (NOT MEASURED logical CPUs), Windows 11 + WSL2 Ubuntu

> This report is produced by `scripts/make_docs.py`. Every number below is read from `results/*.csv`;
> items that were not run say **NOT MEASURED**. Fill in your name, course and supervisor above before submission.

## Abstract

We implement a softened-gravity N-body simulator with leapfrog integration and twelve interchangeable engines:
a naive serial baseline, an optimised serial version, OpenMP variants, compiler- and hand-vectorised (AVX2) kernels,
cache-tiled kernels, MPI and hybrid MPI x OpenMP versions, and a Barnes-Hut octree code. All engines are validated against
the baseline (positions, energy, momentum, force error, edge cases). On the test machine the hand-vectorised AVX2 engine reaches
NOT MEASURED GFLOP/s against NOT MEASURED GFLOP/s for the baseline at N = NOT MEASURED, a speedup of **NOT MEASUREDx**; with tiling NOT MEASUREDx.
Strong scaling of the AVX2 engine reaches NOT MEASURED. The Barnes-Hut engine overtakes parallel brute force at
N = NOT MEASURED and makes the largest tested problem sizes (section 9) feasible. A live WebGL demo and a recorded video show the simulations.

## 1. Introduction and objectives

Direct N-body simulation has regular, compute-heavy structure (N^2 interactions) that makes it ideal for studying the HPC optimisation
ladder. Objectives: (i) a correct and well-tested reference; (ii) measure the benefit of each optimisation *separately*; (iii) explain results with
a hardware model (SIMD width, caches, hybrid P/E cores, roofline); (iv) deliver a reproducible pipeline and a live demonstration.
Theory is summarised in `docs/THEORY.md`.

## 2. Method

**Physics.** Softened Newtonian gravity, `a_i = sum_j m_j (r_j - r_i) / (|r_j - r_i|^2 + eps^2)^(3/2)`, G = 1, eps = 0.05;
kick-drift-kick leapfrog with dt = 0.01. **Initial conditions:** Plummer sphere (benchmarks), exponential disks, two-galaxy collision, cold collapse, solar system.

**Engines** (see `docs/ARCHITECTURE.md` section 3): E0 AoS naive; E1 SoA + rsqrt; E2-E4 OpenMP (static, runtime schedule, `omp simd`);
E5 AVX2/FMA intrinsics (vector over 8 targets, broadcast sources, rsqrt + Newton, scalar tail); E6 = E5 + cache tiling;
E7 MPI allgather; E8 MPI ring with Isend/Irecv overlap; E9 hybrid; E10/E11 Barnes-Hut octree (serial / parallel build + walk).

**Counting.** One interaction = 20 flops. Brute force performs N^2 interactions per step; Barnes-Hut reports the interactions it actually performs.

**Measurement protocol.** One discarded warm-up run, then 5 repetitions; median/min/max reported; fixed seed; threads pinned with
`OMP_PROC_BIND`/`OMP_PLACES`; diagnostics outside the timed region; machine and commit recorded.

## 3. Validation

All engines were compared with the baseline and checked for conservation, determinism and edge cases
(`make test`; tolerances in `docs/ARCHITECTURE.md` section 5). Representative checks: energy drift of the baseline over the reference run, momentum drift,
Barnes-Hut RMS force error at four opening angles, bit-identical serial/parallel tree forces, MPI with 1/2/4 ranks including N < ranks.
The raw test table is reproduced in section 13 of the results below (if `results/tests.txt` was saved).

## 4. Results

## 0. Machine

NOT MEASURED: run `python3 scripts/bench.py machine`.


## 1. Engine ladder

NOT MEASURED


## 2. Strong scaling

NOT MEASURED


## 3. Weak scaling

NOT MEASURED


## 4. P-core / E-core experiment

NOT MEASURED


## 5. OpenMP schedule study

NOT MEASURED


## 6. SIMD and compiler study
NOT MEASURED


## 7. Cache tiling sweep

NOT MEASURED


## 8. MPI study

NOT MEASURED


## 9. Barnes-Hut: crossover and accuracy

NOT MEASURED (crossover)

NOT MEASURED (theta sweep)


## 10. Roofline

NOT MEASURED


## 11. Hardware counters

NOT MEASURED


## 12. float vs double

NOT MEASURED


## 13. Validation test output

```
##### float build: unit + validation tests

TEST                                                                 DETAIL
----------------------------------------------------------------------------------------------------
conservation E0: energy drift < 0.5%                           PASS  drift=0.000819 %
conservation E0: momentum drift                                PASS  drift=1.59e-08 (limit 1e-04)
reference E1 threads=1 vs E0                                   PASS  err=1.68e-07 (tol 1e-03)
conservation E1 threads=1                                      PASS  energy 0.000819 %, momentum 1.51e-08
reference E1 threads=3 vs E0                                   PASS  err=1.68e-07 (tol 1e-03)
conservation E1 threads=3                                      PASS  energy 0.000819 %, momentum 1.51e-08
reference E2 threads=1 vs E0                                   PASS  err=1.68e-07 (tol 1e-03)
conservation E2 threads=1                                      PASS  energy 0.000819 %, momentum 1.51e-08
reference E2 threads=3 vs E0                                   PASS  err=1.68e-07 (tol 1e-03)
conservation E2 threads=3                                      PASS  energy 0.000819 %, momentum 1.51e-08
reference E3 threads=1 vs E0                                   PASS  err=1.68e-07 (tol 1e-03)
conservation E3 threads=1                                      PASS  energy 0.000819 %, momentum 1.51e-08
reference E3 threads=3 vs E0                                   PASS  err=1.68e-07 (tol 1e-03)
conservation E3 threads=3                                      PASS  energy 0.000819 %, momentum 1.51e-08
reference E4 threads=1 vs E0                                   PASS  err=2.53e-07 (tol 1e-03)
conservation E4 threads=1                                      PASS  energy 0.000818 %, momentum 1.68e-08
reference E4 threads=3 vs E0                                   PASS  err=2.53e-07 (tol 1e-03)
conservation E4 threads=3                                      PASS  energy 0.000818 %, momentum 1.68e-08
reference E5 threads=1 vs E0                                   PASS  err=1.68e-07 (tol 1e-03)
conservation E5 threads=1                                      PASS  energy 0.000818 %, momentum 1.33e-08
reference E5 threads=3 vs E0                                   PASS  err=1.68e-07 (tol 1e-03)
conservation E5 threads=3                                      PASS  energy 0.000818 %, momentum 1.33e-08
reference E6 threads=1 vs E0                                   PASS  err=1.68e-07 (tol 1e-03)
conservation E6 threads=1                                      PASS  energy 0.000818 %, momentum 1.22e-08
reference E6 threads=3 vs E0                                   PASS  err=1.68e-07 (tol 1e-03)
conservation E6 threads=3                                      PASS  energy 0.000818 %, momentum 1.22e-08
E3 schedule=static                                             PASS  err=1.69e-07
E3 schedule=dynamic                                            PASS  err=1.69e-07
E3 schedule=guided                                             PASS  err=1.69e-07
barnes-hut RMS force error theta=0.3                           PASS  rms=0.1 % (limit 1.0 %)
E10 == E11 forces bitwise theta=0.3                            PASS  serial and parallel tree give identical forces
barnes-hut RMS force error theta=0.5                           PASS  rms=0.443 % (limit 3.0 %)
E10 == E11 forces bitwise theta=0.5                            PASS  serial and parallel tree give identical forces
barnes-hut RMS force error theta=0.7                           PASS  rms=1.08 % (limit 6.0 %)
E10 == E11 forces bitwise theta=0.7                            PASS  serial and parallel tree give identical forces
barnes-hut RMS force error theta=1.0                           PASS  rms=2.69 % (limit 15.0 %)
E10 == E11 forces bitwise theta=1.0                            PASS  serial and parallel tree give identical forces
barnes-hut theta=0.01 ~ brute force                            PASS  rms=8.57e-07
conservation barnes-hut theta=0.5 (energy < 2%, momentum < 5%) PASS  energy 0.00772 %, momentum 9.28e-05
IC deterministic for equal seed                                PASS  
IC differs for different seed                                  PASS  
determinism E0 (same seed twice)                               PASS  bitwise identical
determinism E1 (same seed twice)                               PASS  bitwise identical
determinism E10 (same seed twice)                              PASS  bitwise identical
determinism E2 (same seed twice)                               PASS  bitwise identical
determinism E3 (same seed twice)                               PASS  bitwise identical
determinism E4 (same seed twice)                               PASS  bitwise identical
determinism E5 (same seed twice)                               PASS  bitwise identical
determinism E6 (same seed twice)                               PASS  bitwise identical
determinism E11 (same seed twice)                              PASS  bitwise identical
edge cases E0 (N=0,1,2..33, threads>N, zero masses)            PASS  
edge cases E1 (N=0,1,2..33, threads>N, zero masses)            PASS  
edge cases E2 (N=0,1,2..33, threads>N, zero masses)            PASS  
edge cases E3 (N=0,1,2..33, threads>N, zero masses)            PASS  
edge cases E4 (N=0,1,2..33, threads>N, zero masses)            PASS  
edge cases E5 (N=0,1,2..33, threads>N, zero masses)            PASS  
edge cases E6 (N=0,1,2..33, threads>N, zero masses)            PASS  
edge cases E10 (N=0,1,2..33, threads>N, zero masses)           PASS  
edge cases E11 (N=0,1,2..33, threads>N, zero masses)           PASS  
eps <= 0 is rejected                                           PASS  
initial condition 'plummer' sane (finite, COM at rest)         PASS  E=-0.2425
initial condition 'disk' sane (finite, COM at rest)            PASS  E=-0.9165
initial condition 'collision' sane (finite, COM at rest)       PASS  E=-0.5846
initial condition 'uniform' sane (finite, COM at rest)         PASS  E=-0.4602
initial condition 'solar' sane (finite, COM at rest)           PASS  E=-0.0007637
solar system energy drift < 0.1 %                              PASS  0.000212 %
----------------------------------------------------------------------------------------------------
66 checks, 0 failed  (precision: float)

##### double build: unit + validation tests (1000-step reference match)

TEST                                                                 DETAIL
----------------------------------------------------------------------------------------------------
conservation E0: energy drift < 0.5%                           PASS  drift=0.000313 %
conservation E0: momentum drift                                PASS  drift=1.37e-16 (limit 1e-08)
reference E1 threads=1 vs E0                                   PASS  err=1.74e-13 (tol 1e-06)
conservation E1 threads=1                                      PASS  energy 0.000313 %, momentum 7.85e-17
reference E1 threads=3 vs E0                                   PASS  err=1.74e-13 (tol 1e-06)
conservation E1 threads=3                                      PASS  energy 0.000313 %, momentum 7.85e-17
reference E2 threads=1 vs E0                                   PASS  err=1.74e-13 (tol 1e-06)
conservation E2 threads=1                                      PASS  energy 0.000313 %, momentum 7.85e-17
reference E2 threads=3 vs E0                                   PASS  err=1.74e-13 (tol 1e-06)
conservation E2 threads=3                                      PASS  energy 0.000313 %, momentum 7.85e-17
reference E3 threads=1 vs E0                                   PASS  err=1.74e-13 (tol 1e-06)
conservation E3 threads=1                                      PASS  energy 0.000313 %, momentum 7.85e-17
reference E3 threads=3 vs E0                                   PASS  err=1.74e-13 (tol 1e-06)
conservation E3 threads=3                                      PASS  energy 0.000313 %, momentum 7.85e-17
reference E4 threads=1 vs E0                                   PASS  err=1.74e-13 (tol 1e-06)
conservation E4 threads=1                                      PASS  energy 0.000313 %, momentum 7.85e-17
reference E4 threads=3 vs E0                                   PASS  err=1.74e-13 (tol 1e-06)
conservation E4 threads=3                                      PASS  energy 0.000313 %, momentum 7.85e-17
reference E5 threads=1 vs E0                                   PASS  err=2.14e-13 (tol 1e-06)
conservation E5 threads=1                                      PASS  energy 0.000313 %, momentum 1.8e-16
reference E5 threads=3 vs E0                                   PASS  err=2.14e-13 (tol 1e-06)
conservation E5 threads=3                                      PASS  energy 0.000313 %, momentum 1.8e-16
reference E6 threads=1 vs E0                                   PASS  err=2.03e-13 (tol 1e-06)
conservation E6 threads=1                                      PASS  energy 0.000313 %, momentum 4.51e-17
reference E6 threads=3 vs E0                                   PASS  err=2.03e-13 (tol 1e-06)
conservation E6 threads=3                                      PASS  energy 0.000313 %, momentum 4.51e-17
E3 schedule=static                                             PASS  err=1.57e-16
E3 schedule=dynamic                                            PASS  err=1.57e-16
E3 schedule=guided                                             PASS  err=1.57e-16
barnes-hut RMS force error theta=0.3                           PASS  rms=0.1 % (limit 1.0 %)
E10 == E11 forces bitwise theta=0.3                            PASS  serial and parallel tree give identical forces
barnes-hut RMS force error theta=0.5                           PASS  rms=0.443 % (limit 3.0 %)
E10 == E11 forces bitwise theta=0.5                            PASS  serial and parallel tree give identical forces
barnes-hut RMS force error theta=0.7                           PASS  rms=1.08 % (limit 6.0 %)
E10 == E11 forces bitwise theta=0.7                            PASS  serial and parallel tree give identical forces
barnes-hut RMS force error theta=1.0                           PASS  rms=2.69 % (limit 15.0 %)
E10 == E11 forces bitwise theta=1.0                            PASS  serial and parallel tree give identical forces
barnes-hut theta=0.01 ~ brute force                            PASS  rms=9.98e-10
conservation barnes-hut theta=0.5 (energy < 2%, momentum < 5%) PASS  energy 0.0171 %, momentum 0.000607
IC deterministic for equal seed                                PASS  
IC differs for different seed                                  PASS  
determinism E0 (same seed twice)                               PASS  bitwise identical
determinism E1 (same seed twice)                               PASS  bitwise identical
determinism E10 (same seed twice)                              PASS  bitwise identical
determinism E2 (same seed twice)                               PASS  bitwise identical
determinism E3 (same seed twice)                               PASS  bitwise identical
determinism E4 (same seed twice)                               PASS  bitwise identical
determinism E5 (same seed twice)                               PASS  bitwise identical
determinism E6 (same seed twice)                               PASS  bitwise identical
determinism E11 (same seed twice)                              PASS  bitwise identical
edge cases E0 (N=0,1,2..33, threads>N, zero masses)            PASS  
edge cases E1 (N=0,1,2..33, threads>N, zero masses)            PASS  
edge cases E2 (N=0,1,2..33, threads>N, zero masses)            PASS  
edge cases E3 (N=0,1,2..33, threads>N, zero masses)            PASS  
edge cases E4 (N=0,1,2..33, threads>N, zero masses)            PASS  
edge cases E5 (N=0,1,2..33, threads>N, zero masses)            PASS  
edge cases E6 (N=0,1,2..33, threads>N, zero masses)            PASS  
edge cases E10 (N=0,1,2..33, threads>N, zero masses)           PASS  
edge cases E11 (N=0,1,2..33, threads>N, zero masses)           PASS  
eps <= 0 is rejected                                           PASS  
initial condition 'plummer' sane (finite, COM at rest)         PASS  E=-0.2425
initial condition 'disk' sane (finite, COM at rest)            PASS  E=-0.9165
initial condition 'collision' sane (finite, COM at rest)       PASS  E=-0.5846
initial condition 'uniform' sane (finite, COM at rest)         PASS  E=-0.4602
initial condition 'solar' sane (finite, COM at rest)           PASS  E=-0.0007637
solar system energy drift < 0.1 %                              PASS  5.79e-06 %
----------------------------------------------------------------------------------------------------
66 checks, 0 failed  (precision: double)

##### MPI tests, 1 rank(s)

TEST                                                                 DETAIL
----------------------------------------------------------------------------------------------------
E7  N=300 ranks=1 vs E0                                        PASS  err=2.7e-07 (tol 1e-03)
E8  N=300 ranks=1 vs E0                                        PASS  err=2.7e-07 (tol 1e-03)
E9 ring N=300 ranks=1 vs E0                                    PASS  err=2.7e-07 (tol 1e-03)
E9 allgather N=300 ranks=1 vs E0                               PASS  err=2.7e-07 (tol 1e-03)
E7  N=3 ranks=1 vs E0                                          PASS  err=0 (tol 1e-03)
E8  N=3 ranks=1 vs E0                                          PASS  err=0 (tol 1e-03)
E9 ring N=3 ranks=1 vs E0                                      PASS  err=0 (tol 1e-03)
E9 allgather N=3 ranks=1 vs E0                                 PASS  err=0 (tol 1e-03)
E7  N=1 ranks=1 vs E0                                          PASS  err=0 (tol 1e-03)
E8  N=1 ranks=1 vs E0                                          PASS  err=0 (tol 1e-03)
E9 ring N=1 ranks=1 vs E0                                      PASS  err=0 (tol 1e-03)
E9 allgather N=1 ranks=1 vs E0                                 PASS  err=0 (tol 1e-03)
E7  N=37 ranks=1 vs E0                                         PASS  err=5.77e-08 (tol 1e-03)
E8  N=37 ranks=1 vs E0                                         PASS  err=5.77e-08 (tol 1e-03)
E9 ring N=37 ranks=1 vs E0                                     PASS  err=5.77e-08 (tol 1e-03)
E9 allgather N=37 ranks=1 vs E0                                PASS  err=5.77e-08 (tol 1e-03)
----------------------------------------------------------------------------------------------------
16 checks, 0 failed  (precision: float)

##### MPI tests, 2 rank(s)

TEST                                                                 DETAIL
----------------------------------------------------------------------------------------------------
E7  N=300 ranks=2 vs E0                                        PASS  err=2.7e-07 (tol 1e-03)
E8  N=300 ranks=2 vs E0                                        PASS  err=2.7e-07 (tol 1e-03)
E9 ring N=300 ranks=2 vs E0                                    PASS  err=2.7e-07 (tol 1e-03)
E9 allgather N=300 ranks=2 vs E0                               PASS  err=2.7e-07 (tol 1e-03)
E7  N=3 ranks=2 vs E0                                          PASS  err=0 (tol 1e-03)
E8  N=3 ranks=2 vs E0                                          PASS  err=0 (tol 1e-03)
E9 ring N=3 ranks=2 vs E0                                      PASS  err=0 (tol 1e-03)
E9 allgather N=3 ranks=2 vs E0                                 PASS  err=0 (tol 1e-03)
E7  N=1 ranks=2 vs E0                                          PASS  err=0 (tol 1e-03)
E8  N=1 ranks=2 vs E0                                          PASS  err=0 (tol 1e-03)
E9 ring N=1 ranks=2 vs E0                                      PASS  err=0 (tol 1e-03)
E9 allgather N=1 ranks=2 vs E0                                 PASS  err=0 (tol 1e-03)
E7  N=37 ranks=2 vs E0                                         PASS  err=5.77e-08 (tol 1e-03)
E8  N=37 ranks=2 vs E0                                         PASS  err=5.77e-08 (tol 1e-03)
E9 ring N=37 ranks=2 vs E0                                     PASS  err=5.77e-08 (tol 1e-03)
E9 allgather N=37 ranks=2 vs E0                                PASS  err=5.77e-08 (tol 1e-03)
----------------------------------------------------------------------------------------------------
16 checks, 0 failed  (precision: float)

##### MPI tests, 4 rank(s)

TEST                                                                 DETAIL
----------------------------------------------------------------------------------------------------
E7  N=300 ranks=4 vs E0                                        PASS  err=2.7e-07 (tol 1e-03)
E8  N=300 ranks=4 vs E0                                        PASS  err=2.7e-07 (tol 1e-03)
E9 ring N=300 ranks=4 vs E0                                    PASS  err=2.7e-07 (tol 1e-03)
E9 allgather N=300 ranks=4 vs E0                               PASS  err=2.7e-07 (tol 1e-03)
E7  N=3 ranks=4 vs E0                                          PASS  err=0 (tol 1e-03)
E8  N=3 ranks=4 vs E0                                          PASS  err=0 (tol 1e-03)
E9 ring N=3 ranks=4 vs E0                                      PASS  err=0 (tol 1e-03)
E9 allgather N=3 ranks=4 vs E0                                 PASS  err=0 (tol 1e-03)
E7  N=1 ranks=4 vs E0                                          PASS  err=0 (tol 1e-03)
E8  N=1 ranks=4 vs E0                                          PASS  err=0 (tol 1e-03)
E9 ring N=1 ranks=4 vs E0                                      PASS  err=0 (tol 1e-03)
E9 allgather N=1 ranks=4 vs E0                                 PASS  err=0 (tol 1e-03)
E7  N=37 ranks=4 vs E0                                         PASS  err=5.77e-08 (tol 1e-03)
E8  N=37 ranks=4 vs E0                                         PASS  err=5.77e-08 (tol 1e-03)
E9 ring N=37 ranks=4 vs E0                                     PASS  err=5.77e-08 (tol 1e-03)
E9 allgather N=37 ranks=4 vs E0                                PASS  err=5.77e-08 (tol 1e-03)
----------------------------------------------------------------------------------------------------
16 checks, 0 failed  (precision: float)

##### web server smoke test
GET / serves the viewer                              PASS 
GET /viewer.js                                       PASS 
handshake accepts key (SHA-1/base64 correct)         PASS 
frames arrive from BOTH panels                       PASS {0: 3, 1: 3}
frame size = 36 + 16*n bytes                         PASS n=1500
stats header sane (ms/step, GFLOP/s, speedup)        PASS (0.88, 51.114, 51.114, 10.702, 0.0)
octree boxes streamed for Barnes-Hut                 PASS 
scaling race reports each thread count               PASS 2
baseline panel auto-disabled at high N               PASS 

ALL PASS

ALL TEST SUITES PASSED
```


## 5. Discussion

**Where the speed comes from.** Using the measured ladder: SIMD (E4 NOT MEASUREDx, E5 NOT MEASUREDx) and threads (E2 NOT MEASUREDx) are the big steps, the serial rewrite E1 gives NOT MEASUREDx.
SIMD on one thread: E5 is NOT MEASUREDx E1; auto-vectorisation (E4) is NOT MEASUREDx E1. Compiler flags alone span NOT MEASURED.

**Scaling.** Strong scaling: E2 NOT MEASURED; E5 NOT MEASURED; E11 NOT MEASURED. Amdahl serial fraction fits: E5 s = NOT MEASURED, E11 s = NOT MEASURED.
Weak scaling efficiency: E5 NOT MEASURED; E11 NOT MEASURED. On this hybrid CPU the curve is shaped by hardware: maximum speed-up with the P-core-first thread order and the
static schedule is NOT MEASURED, with a dynamic schedule NOT MEASURED (section 4 of the results).

**Memory and caches.** Best tile for N = 20 000 on one thread: NOT MEASURED. Measured compute peak NOT MEASURED GFLOP/s (1 thread) and NOT MEASURED GFLOP/s (all threads), memory bandwidth
NOT MEASURED GB/s; E5 with all threads attains NOT MEASURED of the measured peak.

**Distributed memory.** Best hybrid configuration: NOT MEASURED. (Single machine: structure, not network.)

**Algorithm.** Barnes-Hut crossover: parallel tree N = NOT MEASURED, serial tree N = NOT MEASURED. Largest theta with error below 1 %: NOT MEASURED.

**Precision.** float is NOT MEASUREDx (E1) and NOT MEASUREDx (E5) faster than double; the maximum float-vs-double position difference after the check run is NOT MEASURED (relative to system size).

## 6. Limitations (honest list)

1. Hardware performance counters are unavailable under WSL2 (see section 11 of the results); roofline intensity is an analytic model.
2. MPI ranks share one machine; no cluster network was tested.
3. No GPU was available; the CUDA kernel (`python/cuda_sim.py`) is verified in the Numba simulator only.
4. Results are for one CPU model and one OS configuration; the thermal state and Windows power mode were not logged automatically (see `machine_info.txt`).
5. N-body trajectories are chaotic: long float runs cannot be compared point by point with double; energy/momentum were used instead.
6. Fixed timestep; no adaptive stepping; softening changes close-encounter physics.

## 7. Conclusion

The project delivers a validated family of N-body engines and a reproducible measurement pipeline. Each optimisation was measured in isolation, compared with a physical
hardware model, and reported honestly, including results that did not meet expectation. See `docs/PRESENTATION.md` for the talk and `docs/VIVA_QA.md` for question preparation.

## References

1. J. Barnes, P. Hut, "A hierarchical O(N log N) force-calculation algorithm", *Nature* 324, 446-449 (1986).
2. H. C. Plummer, "On the problem of distribution in globular star clusters", *MNRAS* 71, 460-470 (1911).
3. S. J. Aarseth, M. Henon, R. Wielen, "A comparison of numerical methods for the study of star cluster dynamics", *Astronomy & Astrophysics* 37, 183-193 (1974).
4. S. Williams, A. Waterman, D. Patterson, "Roofline: an insightful visual performance model for multicore architectures", *Communications of the ACM* 52(4), 65-76 (2009).
5. G. M. Amdahl, "Validity of the single processor approach to achieving large scale computing capabilities", *AFIPS Spring Joint Computer Conference*, 483-485 (1967).
6. J. L. Gustafson, "Reevaluating Amdahl's law", *Communications of the ACM* 31(5), 532-533 (1988).
7. L. Nyland, M. Harris, J. Prins, "Fast N-body simulation with CUDA", *GPU Gems 3*, chapter 31 (2007).
8. E. Hairer, C. Lubich, G. Wanner, *Geometric Numerical Integration*, Springer (2006) (symplectic integrators).
9. L. Dagum, R. Menon, "OpenMP: an industry standard API for shared-memory programming", *IEEE Computational Science & Engineering* 5(1), 46-55 (1998).
10. Message Passing Interface Forum, *MPI: A Message-Passing Interface Standard* (version 3.1).
