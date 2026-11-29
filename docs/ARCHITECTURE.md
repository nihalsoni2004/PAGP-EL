# ARCHITECTURE

## 1. Repository map

```
NBodyForge/
  CMakeLists.txt  Makefile              build system and one-command targets
  src/core/       types, RNG, initial conditions, diagnostics, timer, CLI parser
  src/engines/    engine.hpp (interface) + kernels.hpp (force loops) + E0..E11 + factory
  src/tree/       octree.{hpp,cpp}       Barnes-Hut tree (parallel build, iterative walk)
  src/mpi/        comm.hpp               block partition helpers
  src/server/     server.cpp             HTTP + WebSocket server, simulation sessions
  src/main.cpp                           `nbf` command-line driver (timing, CSV, validation hooks)
  bench/          peak_flops.cpp stream_triad.cpp     roofline micro-benchmarks
  tests/          test_all.cpp test_mpi.cpp ws_smoke.py
  scripts/        bench.py make_plots.py make_docs.py render_video.py setup_wsl.sh run_*.sh ...
  web/            index.html viewer.js style.css      WebGL viewer (no libraries)
  python/         nbody_numba.py (S1)  cuda_sim.py (S2)   stretch goals
  results/        CSV files written by bench.py (+ machine_info.txt)
  docs/           THEORY, ARCHITECTURE, VIVA_QA, PRESENTATION, TROUBLESHOOTING, RESULTS*, REPORT*, figures/, demo/
```

## 2. How the pieces fit

```
            +-------------------- nbf (CLI) ---------------------+
 IC (ic.cpp)|  makeIC -> Particles -> IEngine::init/step/getState |-> CSV row
            +------------------------+----------------------------+
                                     |
              +----------------------+-----------------------+
              |            engines (factory.cpp)             |
              | E0 naive  E1 opt  E2-E4 OpenMP  E5/E6 AVX2   |
              | E7-E9 MPI/hybrid   E10/E11 Barnes-Hut        |
              +----------+------------------+----------------+
                         |                  |
                  kernels.hpp           octree.cpp
                                     
 bench.py --calls--> nbf --writes--> results/*.csv --> make_plots.py --> docs/figures/*.png
                                                   \--> make_docs.py  --> docs/RESULTS.md, REPORT.md

 browser <--WebSocket frames-- nbodyforge_server (2 simulation threads: E0 | chosen engine)
```

### The engine interface (`engines/engine.hpp`)

`init(Particles, Params)`, `step()`, `getState()`, `flopsPerStep()`, optional `commSeconds()`, `getAccel()`, `treeBoxes()`.
Because every engine hides behind this interface, the *same* test, benchmark and server code drives all of them.
`SoAEngine` implements leapfrog once; a subclass only supplies `computeAccel()`.
`E0` is deliberately separate (Array-of-Structures, own integrator) and compiled in its own library with plain `-O2`.

### Why E0 is compiled with `-O2` and no `-march=native`
A baseline at `-O0` would inflate every speedup dishonestly. `-O2` is what an ordinary release build would use.
The compiler-flag study (`bench.py simd`) separately shows the effect of `-O0 ... -O3 -march=native -ffast-math`.

## 3. Engine table

| id | name | data | parallelism | kernel | notes |
|---|---|---|---|---|---|
| E0 | serial_naive | AoS | 1 thread | scalar, sqrt + divide | baseline, all N^2 pairs |
| E1 | serial_opt | SoA | 1 thread | scalar, rsqrt + Newton | -O3 -march=native |
| E2 | omp_static | SoA | OpenMP static | scalar | |
| E3 | omp_sched | SoA | OpenMP runtime schedule | scalar | `--sched --chunk` |
| E4 | omp_simd_auto | SoA | OpenMP static | `#pragma omp simd` | compiler vectorises |
| E5 | omp_simd_avx2 | SoA | OpenMP runtime schedule | AVX2/FMA intrinsics | scalar tail loop |
| E6 | omp_tiled | SoA | OpenMP runtime schedule | AVX2 + tiling | `--tile --iblock` |
| E7 | mpi_allgather | SoA | MPI, 1 thread/rank | AVX2 | blocking Allgatherv |
| E8 | mpi_ring_overlap | SoA | MPI ring | AVX2 | Isend/Irecv overlap |
| E9 | hybrid_mpi_omp | SoA | MPI x OpenMP | AVX2 | `--comm ring|allgather` |
| E10 | barnes_hut_serial | SoA + tree | 1 thread | tree walk | `--theta` |
| E11 | barnes_hut_omp | SoA + tree | OpenMP | tree walk | parallel build + walk |

## 4. Build options

| option | default | meaning |
|---|---|---|
| `USE_DOUBLE` | OFF | `real = double` (validation build, directory `build-double`) |
| `ENABLE_MPI` | ON | build E7-E9 if MPI is found (otherwise a warning, engines say "not built") |
| `ENABLE_AVX2` / `ENABLE_NATIVE` | ON / ON | AVX2 engines; `-march=native` |
| `NBF_OPT_FLAGS` | `-O3` | optimisation flags of the fast engines (used by the compiler-flag study) |
| `BUILD_TESTS` | ON | test programs + CTest |

## 5. Validation (`make test`)

Tolerances are fixed in code (`tests/test_common.hpp`, `tests/test_all.cpp`) and are not tuned per engine.

| check | method | tolerance |
|---|---|---|
| engine vs E0 | N=512 Plummer; max position error / RMS radius | double: 1000 steps, 1e-6; float: 50 steps, 1e-3 |
| energy | `|dE/E|` after the run | < 0.5 % (brute force), < 2 % (Barnes-Hut) |
| momentum | `|dP| / sum(m|v|)` | double 1e-8, float 1e-4; Barnes-Hut 5 % |
| Barnes-Hut force error | RMS relative force error vs E0, N=2000 | theta .3/.5/.7/1.0: 1 / 3 / 6 / 15 % |
| theta -> 0 | theta=0.01 vs brute force | 1e-8 (double), 1e-4 (float) |
| E10 vs E11 | serial and parallel tree forces | bit-identical |
| determinism | same seed twice, every engine | bit-identical |
| edge cases | N = 0, 1, 2, 3, 7, 8, 9, 15, 17, 33; threads > N; zero masses; eps <= 0 rejected | match E0 / finite / throws |
| MPI | E7, E8, E9 (ring+allgather) with 1, 2, 4 ranks; N = 300, 37, 3, 1 | same tolerances as above |
| web | `tests/ws_smoke.py`: HTTP, handshake, frames from both panels, octree, race, baseline skip | pass/fail |

The limits are deliberately looser than what we observe (they must hold on any machine/compiler); the observed
values are printed in the test table.

## 6. Demo server protocol

One port serves files and WebSocket. Browser -> server: text commands
`start n= ic= engine= threads= theta= dt= tree=`, `pause`, `resume`, `tree 0|1`, `race engine= n= threads=1,2,4`.
Server -> browser: binary frame `NBF1` (36-byte header + `n x (x,y,z,speed)` float32) per panel, `NBT1` octree boxes, JSON text
for `info`, `error`, `race`, `race_done`. Details in the header comment of `src/server/server.cpp`. The WebSocket layer (SHA-1, base64,
framing) is ~80 lines written for this project (no library available offline).

Energy drift shown in the demo is exact for N <= 20 000 and a (noisy) sampled estimate above; the graph label says which.

Left panel = E0 at 1 thread, right = chosen engine (dropdown: E7, E8, E6, E5, E9, E11, E2). If N > 30 000 the baseline panel is skipped (it would take
seconds per step) and the speedup is **estimated** from a measured E0 interactions/second rate times N^2; the
overlay says "(estimated)" in that case and "(live)" otherwise.

## 7. CSV schema (all files in `results/`)

`engine,N,threads,ranks,steps,theta,tile,seconds_median,seconds_min,seconds_max,gflops,interactions_per_sec,speedup_vs_E0,efficiency,git_commit,timestamp,`
`comm_seconds,sched,chunk,ic,precision,energy_drift_pct,momentum_drift_pct,tag,force_rms_error_pct`

`seconds_*` is the time of `steps` steps (median/min/max of the repetitions). `speedup_vs_E0` and `efficiency` are filled by
`bench.py` after the runs (speedup uses per-step time of E0 at the same N and IC; efficiency = speedup over the same
engine at 1 thread / (threads x ranks)). Blank = reference run missing = not measured.

## 8. Design decisions and honest deviations

* **All pairs, no Newton's third law** in the fast engines: needed for race-free parallelism (section 8 of THEORY).
* **Scalar kernel uses `rsqrtss` + Newton for float**; E0 keeps `sqrt` + divide (that *is* the baseline).
* **Allocator** uses `std::aligned_alloc` with 64-byte alignment (spec said 32; 64 = cache line, also satisfies AVX2).
  The kernels use unaligned loads (`loadu`) because MPI blocks start at arbitrary offsets; on aligned addresses they cost the same.
* **MPI engines in the live demo** run as a separate `mpirun nbf --stream <fifo>` job started by the server (MPI cannot run inside
  the server process). Rank 0 writes frames to a FIFO; the server forwards them to the browser and adds the speedup. Pause = SIGSTOP of the job, stop = closing the pipe.
* **Octree depth is limited** (22 levels for float) and coincident particles merge into one leaf; documented in `octree.cpp`.
* **Roofline intensity is analytic** (assumes sources stream from memory) and says so on the plot.
* **Tests were developed on a 1-core Linux sandbox**: correctness (all tests incl. MPI with oversubscribed ranks) was verified
  there, but *no performance number was measured there*. All performance claims come from running `make bench` on your machine.
* **Not implemented** (stretch): S3 OpenCL/SYCL, S4 OpenACC, S5 PyTorch. S1 (Numba) and S2 (CUDA kernel in the Numba simulator) are included.
