# START HERE: the whole project explained from zero

You do not need to know anything about the topic. Read this file once, then run the demo while reading section 5.

---

## 1. The project in one paragraph

Stars in a galaxy pull on each other with gravity. To predict how a star cluster moves, a computer must work out, for **every
star, the pull from every other star**, then move all stars a tiny step in time, and repeat thousands of times. With 20 000 stars
that is 400 million pair-calculations *per step*. A naive program is painfully slow. **This project is a collection of 12
programs ("engines") that solve the same problem, each one faster than the last for a specific, explainable reason**, plus tools
that measure, test and visualise them. The thing you are demonstrating is *how to make a program run 10x-1000x faster on an ordinary
laptop* and *how to prove it*.

## 2. Background concepts (plain language)

**N-body simulation.** N objects (stars) with positions, velocities and masses. Gravity gives each star an acceleration; we update
velocity then position in small time steps. Used in astrophysics (galaxies, star clusters), and the same maths appears in molecular
dynamics, plasma physics and computer graphics.

**Why it is slow: O(N^2).** Every star interacts with every other star, so work grows with N x N. Ten times more stars = 100 times more work.

**Softening.** If two stars get extremely close the force becomes huge and the simulation breaks. We add a small "fuzziness" length so
the force stays finite.

**Leapfrog (the time stepper).** A method that moves stars forward in time while keeping total energy almost constant. That is our
**correctness check**: if the energy drifts wildly, the simulation is wrong. The energy graph in the UI is exactly this check.

**Speedup.** `time of the slow program / time of the fast program`. "39x" means 39 times faster.

**GFLOP/s.** Billions of arithmetic operations per second. It measures how hard the processor is working, independent of problem size.
(We count 20 operations per star-pair interaction, a standard convention.)

**The hardware ideas that give speed** (each is one engine):
1. **Memory layout (E1).** Store all x-coordinates together, all y together... instead of one record per star. The processor reads
   contiguous memory much faster and wastes nothing.
2. **Threads / OpenMP (E2, E3).** Your CPU has several cores (your i5-1240P: 12 cores, 16 threads). Split the stars among cores so all
   work at the same time.
3. **SIMD / AVX2 (E4, E5).** One CPU instruction can do the same operation on **8 numbers at once**. E5 uses this by hand.
4. **Cache tiling (E6).** The CPU has small, very fast memories (caches). Processing the data in blocks that fit in cache avoids waiting for slow RAM.
5. **MPI (E7, E8, E9).** The way supercomputers split a problem over many machines: separate processes that send each other messages.
   We run it on one laptop to study the technique.
6. **Barnes-Hut (E10, E11).** A smarter *algorithm*: far-away groups of stars are treated as one big star, using a tree structure
   (octree). Work drops from N^2 to about N log N, so 100 000+ stars become possible. It is slightly approximate; the knob **theta**
   controls accuracy vs speed.

**P-cores and E-cores.** Your laptop CPU mixes 4 fast cores (P) and 8 slow ones (E). Adding threads does not speed things up evenly;
the project has an experiment that shows this.

**Amdahl's law.** If a part of the program cannot be parallelised, it caps the maximum speedup however many cores you add.

## 3. The 12 engines in one line each

| id | name | in one line |
|---|---|---|
| E0 | serial_naive | the slow reference: one core, simple code (everything is compared to this) |
| E1 | serial_opt | better memory layout and a cheaper 1/sqrt, still one core |
| E2 | omp_static | uses all cores (equal split) |
| E3 | omp_sched | all cores, choosable work-sharing policy |
| E4 | omp_simd_auto | all cores + compiler-made vector instructions |
| E5 | omp_simd_avx2 | all cores + hand-written AVX2 (8 numbers per instruction): the fastest brute force |
| E6 | omp_tiled | E5 + cache blocking |
| E7 | mpi_allgather | multi-process; everyone shares positions at once |
| E8 | mpi_ring_overlap | multi-process; data circulates in a ring while computing |
| E9 | hybrid_mpi_omp | processes x threads together |
| E10 | barnes_hut_serial | tree algorithm, one core |
| E11 | barnes_hut_omp | tree algorithm, all cores |

(The web demo's dropdown lists the 7 fastest engines of the benchmark: E7, E8, E6, E5, E9, E11, E2. E7-E9 are MPI: the server starts them with `mpirun`, so OpenMPI must be installed. E0 is always the left panel.)

## 4. What this project is useful for

* **Learning/teaching HPC:** it is a complete, measurable example of every major optimisation technique in one codebase.
* **Real science:** galaxy and cluster dynamics; the same techniques speed up molecular dynamics, fluid particle methods, ray tracing, finance Monte-Carlo, machine-learning kernels.
* **Skills shown:** C++17, OpenMP, SIMD intrinsics, MPI, algorithms, testing, benchmarking methodology, web visualisation, reproducible reporting.

## 5. The web UI, control by control (matches your screenshot)

**Top bar:** "NBodyForge" title; green **connected** badge = browser is talking to the C++ server (red = reload the page / restart server).

**Controls**
| control | what it does |
|---|---|
| **Particles** slider | number of stars N, from 1 000 to 200 000 (logarithmic slider). Above 30 000 the left baseline panel switches off (too slow) and speedup becomes *estimated*. |
| **Right-panel engine** | which engine runs on the right (the 7 fastest; E6 default). Left is always E0. |
| **Threads / processes** | CPU threads for OpenMP engines; number of processes for E7/E8; total threads for E9 (2 processes). |
| **Theta** | Barnes-Hut accuracy knob (only matters for E10/E11). Higher = faster, rougher. |
| **Timestep dt** | size of each time step. Smaller = more accurate, slower motion per step. |
| **Plummer cluster / Galaxy / Collision / Cold collapse** | the starting situation: a round star cluster; a spinning disk galaxy; two galaxies crashing; a cloud collapsing under gravity. |
| **Pause / Reset** | freeze both simulations / restart from the same initial state. |
| **Scaling race** | runs the *same* simulation with 1, 2, 4, 8, 16 threads one after another and draws bars (measured steps/second) with dashed "ideal" markers. Shows that doubling threads does not double speed. |
| **trails** | stars leave fading streaks (shows orbits). |
| **octree overlay** | for E10/E11: draws the green boxes of the tree. Dense regions get smaller boxes. |
| **colour by speed** | blue = slow, orange = fast stars. |
| **Mouse** | drag = rotate, wheel = zoom; both panels share the camera. |

**Each panel (left = baseline, right = your engine)** shows in the lower-left text:
* `steps/s` and `ms/step`: how many simulation steps per second / how long one step takes. **This is the speed.**
* `GFLOP/s`: arithmetic throughput. (For Barnes-Hut a second "N^2-equivalent" number is shown, because it does less work.)
* `stream ... fps`: how many frames per second the browser receives. It is *not* the speed of the physics. The slow baseline can show 0 fps because one step takes seconds.
* `step`, `N`: steps done so far and number of stars.

**Big green number (top right of right panel)** = speedup: baseline time per step / your engine's time per step. "(live)" means both
panels are running and it is measured; "(estimated)" means the baseline is off and it uses a measured rate x N^2.

**Energy drift graph (bottom-right of each panel):** how much the total energy has changed in percent. It must stay tiny (here ~1e-4 %).
Label says "(exact)" up to 20 000 stars and "(rough estimate)" above that, because computing exact energy is itself N^2 work.

### Reading YOUR screenshot (13 000 stars)
* Left E0: 2326 ms per step = 0.4 steps/s, 1.5 GFLOP/s. (13 000 x 13 000 x 20 operations = 3.4 billion operations per step.)
* Right E5 with 8 threads: 58.9 ms per step = 17 steps/s, 57.4 GFLOP/s.
* Speedup = 2326 / 58.9 = **39.5x**. Same stars, same physics, ~40 times faster.
* Left panel looks frozen ("0 fps, step 2"): each of its steps takes 2.3 seconds. That *is* the demonstration.

### Why your first screenshot said 0.7x (N = 1 100)
With very few stars the work per step is tiny, so the cost of coordinating 8 threads is comparable to the work, and the demo also
gave work to the threads in chunks that were too coarse for small N (only ~2 of 8 threads got work). **I fixed the chunk size and the
energy graph in the updated version** (the old graph used a noisy sampled estimate above 3 000 stars, which could show a fake -2.9 %
drift; the true value is ~0.0003 %). Rebuild: `make build`. Small N being slower in parallel is also a legitimate lesson ("parallelism needs enough work").

## 6. How to demonstrate this to your professor

**Before the meeting (10 minutes)**
1. Plug in the laptop, Windows power mode "Best performance", close heavy programs.
2. `cd NBodyForge && make build && make test` (shows 0 failures). `make demo`, open http://localhost:8000, click Reset.
3. Run the real measurements once: `make bench && make plots && make docs` (long). Then `docs/RESULTS.md` and `docs/figures/` hold *your* numbers.
4. Have `docs/figures/ladder_speedup.png` and `docs/demo/collision.mp4` (`make video`) ready as a fallback if the live demo misbehaves.

**Suggested 10-minute flow** (details and slide list in `docs/PRESENTATION.md`)
1. *(1 min) Problem.* "Gravity between N stars costs N x N per step; 13 000 stars = 169 million interactions per step."
2. *(1 min) Approach.* "Twelve engines, one change at a time, always checked against the naive version."
3. *(2 min) Correctness.* Show `make test` output: 66 checks, energy and momentum conserved, MPI with 1/2/4 processes.
4. *(3 min) Live demo.* Particles 13 000, E5, 8 threads: point at the 39x number; press Collision, rotate; point at the energy graph staying tiny.
   Switch to E11, tick octree overlay, move theta. Click Scaling race and explain why bars fall short of the dashed lines.
5. *(2 min) Measured results.* Ladder figure, scaling figure, Barnes-Hut crossover figure, roofline figure from your own `make bench` data.
6. *(1 min) Limits.* No `perf` counters in WSL, MPI on one machine only, no GPU; stretch goals Numba and CUDA-simulator included.

**Say these sentences**
* "Every number on the slides is generated from CSV files by script; nothing is typed by hand."
* "The speedup on screen is measured live; above 30 000 stars the baseline is off and the screen says *estimated*."
* "Energy stays constant to about 1e-4 percent, which tells us the physics is right, not just fast."

**Do not claim**: that the demo numbers are the benchmark results (benchmarks are `make bench`); anything about GPUs; any number you cannot find in `docs/RESULTS.md`.

**Likely professor questions**: see `docs/VIVA_QA.md` (55 questions with answers). The five most likely: why O(N^2)? why leapfrog? what is SIMD? why does scaling stop at ~4-8 threads (P/E cores)? when does Barnes-Hut beat brute force?

## 7. Cheat sheet
```
make build        compile            make test       all correctness tests
make demo         web demo (port 8000)  make video    render collision video
make bench        all experiments (slow) make plots    figures from CSVs
make docs         generate report    build/nbf --list   list engines
build/nbf --engine E5 --n 20000 --steps 10 --threads 8 --energy     one measured run
```
If something breaks: `docs/TROUBLESHOOTING.md`.
