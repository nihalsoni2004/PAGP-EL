# NBodyForge: parallel N-body gravity on a hybrid-core laptop

A softened-gravity N-body simulator with **12 command-line engines (E0–E11)** (naive serial → SoA → OpenMP → AVX2 SIMD →
cache tiling → MPI / hybrid → Barnes-Hut octree), a complete validation suite, a measurement pipeline that turns real runs
into CSV → figures → report, a live WebGL demo (baseline vs your engine, side by side) and a video renderer.

The live demo offers **7 engines** in its dropdown; E0 is always the fixed baseline. Engines omitted from the dropdown remain
available from the command line and benchmark tools. See the full engine list below.

> **Honesty rule of this repo:** no performance number is typed by hand. Everything in `docs/RESULTS.md` and `docs/REPORT.md`
> is generated from CSV files that *your* machine produces with `make bench`. Until you run it those documents say
> **NOT MEASURED**. See `ATTRIBUTION.md`.

## Quick start (Ubuntu on WSL2, i5-1240P or any x86-64 Linux with AVX2)

```bash
bash scripts/setup_wsl.sh      # once: g++, cmake, OpenMPI, Python libs, ffmpeg
make build                     # float build (all engines)
make test                      # float + double + MPI(1,2,4 ranks) + web tests  -> results/tests.txt
make demo                      # live demo: open http://localhost:8000 in your Windows browser
```
Then the measurements (plug in the laptop, close other programs; takes a while):
```bash
make quick-ladder              # ~2 min: all 12 command-line engines at N=13000, prints a table (best for slides)
make accuracy                  # accuracy of every engine vs E0 -> results/engine_accuracy.csv
make bench                     # all 13 experiments -> results/*.csv
make plots                     # -> docs/figures/*.png
make docs                      # -> docs/RESULTS.md, docs/REPORT.md  (numbers come only from the CSVs)
make video                     # -> docs/demo/collision.mp4
```
Single run by hand: `build/nbf --engine E5 --n 20000 --steps 10 --threads 8 --energy` (see `build/nbf --list`).

## The engines

The table lists all 12 command-line engines. The web demo dropdown is a smaller selection (E7, E8, E6, E5, E9, E11, E2);
its left panel always runs E0 as the baseline.

| id | name | idea |
|---|---|---|
| E0 | serial_naive | AoS baseline, sqrt+divide, `-O2` |
| E1 | serial_opt | SoA, rsqrt+Newton, `-O3 -march=native` |
| E2 / E3 | omp_static / omp_sched | OpenMP; runtime schedule `--sched --chunk` |
| E4 | omp_simd_auto | `#pragma omp simd` |
| E5 | omp_simd_avx2 | AVX2/FMA intrinsics, 8 targets per register, scalar tail |
| E6 | omp_tiled | E5 + cache blocking (`--tile --iblock`) |
| E7 / E8 / E9 | mpi_allgather / mpi_ring_overlap / hybrid_mpi_omp | MPI blocking, ring with overlap, MPI × OpenMP |
| E10 / E11 | barnes_hut_serial / barnes_hut_omp | octree, `--theta`, parallel build + walk |

## Where is what (checklist for the examiner and for you)

| deliverable | location |
|---|---|
| **beginner explanation + how to demo** | `docs/START_HERE.md` |
| all source code | `src/`, `bench/`, `tests/` |
| understand the theory | `docs/THEORY.md` |
| design, tolerances, CSV schema, deviations | `docs/ARCHITECTURE.md` |
| tests (float, double, MPI, web) | `make test`, output in `results/tests.txt` |
| experiments (13) | `scripts/bench.py` → `results/*.csv`; descriptions in `docs/RESULTS.md` |
| figures (13) | `docs/figures/` (from `make plots`) |
| full report | `docs/REPORT.md` (generated from `docs/REPORT.template.md`) |
| presentation + demo script | `docs/PRESENTATION.md` |
| viva preparation (55 Q&A) | `docs/VIVA_QA.md` |
| problems on WSL | `docs/TROUBLESHOOTING.md` |
| live web demo | `make demo` (`web/`, `src/server/`) |
| video | `make video` → `docs/demo/collision.mp4` |
| stretch S1 Numba / S2 CUDA-kernel simulator | `python/` |

The 13 experiments: machine info, engine ladder, strong scaling, weak scaling, P-core/E-core placement, OpenMP schedule study
(incl. false sharing), SIMD + compiler flags, cache-tile sweep, MPI/hybrid matrix, Barnes-Hut crossover and theta accuracy, roofline,
`perf` counters (auto-skipped if WSL has none), float vs double.

## Status of this delivery

| item | status |
|---|---|
| Engines E0-E11 | implemented; all pass validation (float 66 checks, double 66, MPI 16 × 3 rank counts) |
| Live demo (WebGL + WebSocket server) | implemented; dropdown = the 7 fastest engines of the benchmark (E7, E8, E6, E5, E9, E11, E2); MPI engines are started through `mpirun` by the server |
| Benchmark pipeline | implemented; pipeline verified end-to-end on tiny sizes; **real numbers: run `make bench`** |
| Report / results | generator implemented; **content appears after `make bench`** |
| Stretch S1 Numba, S2 CUDA-kernel (simulator) | implemented and verified; S3 OpenCL/SYCL, S4 OpenACC, S5 PyTorch: **not implemented** |

Things I could not do for you: run the benchmarks on your i5-1240P, view the web page in a real browser (the JavaScript was
syntax-checked and the server protocol tested with a scripted client), and record your Windows power mode.

## Before you submit
1. Run `make all` on the laptop (plugged in, Best-performance power mode) and write the power mode into `results/machine_info.txt`.
2. Open every figure and read the "What the numbers say" bullets in `docs/RESULTS.md`; make sure you can explain each.
3. Fill your name/course in `docs/REPORT.template.md`, run `make docs`; convert `docs/REPORT.md` to PDF/Word if required (e.g. `pandoc docs/REPORT.md -o REPORT.pdf`).
4. Add your university's AI-assistance declaration (see `ATTRIBUTION.md`).
5. `git log` shows the development history; commit your `results/` and `docs/figures/`.

License: for coursework use; cite the references in the report.
