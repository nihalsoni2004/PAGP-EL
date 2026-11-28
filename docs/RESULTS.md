# RESULTS (generated)

_Generated 2026-11-28 by `scripts/make_docs.py` from `results/*.csv`. Do not edit by hand: re-run `make docs`. Anything that was not run says **NOT MEASURED**._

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

