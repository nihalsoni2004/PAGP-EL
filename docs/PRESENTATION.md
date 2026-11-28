# PRESENTATION: 18 slides, 12-15 minutes + live demo

Build the slides in PowerPoint/Google Slides. Every figure is a PNG in `docs/figures/` (generated from YOUR data by
`make plots`). Put the **numbers from `docs/RESULTS.md`** on the slides, not numbers from this outline.
Each slide below: title, what goes on it, what you say (about 40-60 s).

| # | Slide | On the slide | What you say |
|---|---|---|---|
| 1 | **Title** | NBodyForge, your name, course, one screenshot of the demo | "I built a gravitational N-body simulator and measured, step by step, how far one laptop can be pushed." |
| 2 | **The problem** | Formula for a_i, picture of a galaxy | "Every star pulls on every other: N^2 pairs. 20 000 stars = 400 million interactions per step." |
| 3 | **Why it is a good HPC problem** | 3 bullets: lots of arithmetic, regular, many fixes | "Simple maths, huge work. Each optimisation is a separate idea I can test on its own." |
| 4 | **The plan: the engine ladder** | Table E0..E11 (ARCHITECTURE section 3) | "Twelve engines behind one interface. Same test, benchmark and demo drive all of them." |
| 5 | **Correctness first** | Test table screenshot (`make test`) | "66 checks in float, the same in double, MPI with 1/2/4 ranks. Energy and momentum conserved. No speed number counts unless the engine matches the reference." |
| 6 | **Step 1: memory layout + simple maths** | AoS vs SoA drawing; E1 number | "SoA and rsqrt. The honest result: [your E1 speedup]. A good baseline makes later gains real." |
| 7 | **Step 2: SIMD** | `simd_study.png` | "8 stars per instruction. Compiler auto-vectorisation [E4 x] vs hand AVX2 [E5 x]." |
| 8 | **Step 3: threads** | `strong_scaling.png` | "Speedup [x] at [p] threads, Amdahl fit s = [..]." |
| 9 | **The hybrid-CPU story** | `pcore_ecore.png` | "Why the curve bends: P-cores, hyper-threads, E-cores. I pinned threads to show it." |
| 10 | **Scheduling and false sharing** | `schedule_study.png` | "Brute force: all work equal. Barnes-Hut on a galaxy collision: uneven. [what you measured]." |
| 11 | **Cache tiling** | `tile_sweep.png` with cache lines | "I swept the tile size. [Result: helped by X% / did not help because ...]. Both are valid findings." |
| 12 | **MPI and hybrid** | `mpi_study.png` | "Blocking allgather vs ring overlap; compute vs wait time; ranks x threads matrix. One machine, so this is about structure." |
| 13 | **A better algorithm: Barnes-Hut** | Octree picture (demo overlay screenshot) | "Group far stars: N log N. theta trades accuracy for speed." |
| 14 | **Crossover** | `bh_crossover.png` + `bh_accuracy.png` | "Brute force wins below N = [crossover]; above it the tree wins; I reached N = 200 000. theta = [..] keeps force error below 1 %." |
| 15 | **Roofline** | `roofline.png` | "Measured peak and bandwidth. N-body is compute-bound; E5 reaches [x]% of peak." |
| 16 | **Putting it together** | `ladder_speedup.png` | "Overall [E5/E11 speedup] over the naive baseline, every step measured." |
| 17 | **LIVE DEMO** | switch to browser (see script) | see below |
| 18 | **Limits and conclusions** | 3 limits, 3 lessons | "WSL2: no perf counters; one machine for MPI; float only chaotic comparison. Lesson: measure, don't guess." |

## Live demo script (3-4 minutes)

Before the talk: `make demo`, open http://localhost:8000, click **Reset** once, check the stream shows both panels. Plug in the laptop.

1. (20 s) Default: 20 000 stars, Plummer cluster, E5 with 8 threads. "Left is the naive baseline, right is my AVX2+OpenMP engine; same start, same physics. The green number is measured live."
2. (30 s) Press **Collision**. Drag to rotate. "Two galaxies merge, energy drift graph bottom-right stays tiny: leapfrog conserves energy."
3. (30 s) Switch engine to **E11 Barnes-Hut**, tick **octree overlay**. "The green boxes are the tree cells; dense regions get finer boxes."
4. (30 s) Move the **theta** slider. "Larger theta = coarser tree = faster but less accurate."
5. (40 s) Click **Scaling race**. "The same simulation with 1, 2, 4, 8, 16 threads. Orange bars measured, green dashes ideal. The gap is Amdahl and the hybrid cores."
6. (30 s) Set N to 150 000 and engine E11. "Baseline panel switches off (too slow); speedup becomes 'estimated' and says so. Brute force at this size is 22 billion interactions per step."

**If the demo fails:** show `docs/demo/collision.mp4` (rendered by `make video`) and the screenshots; say it calmly: "the server runs in WSL; here is the recorded run from the same engine."

## Timing plan (15 min)
Slides 1-5: 3 min. 6-12: 5 min. 13-16: 3 min. Demo: 3 min. 18: 1 min. Questions: use `VIVA_QA.md`.

## Speaker tips
* Never say a number you cannot point to in RESULTS.md. If asked "is that measured?" the answer is always "yes, `results/<file>.csv`, commit <hash>".
* When a result is unexciting (tiling gave nothing, E1 barely beats E0) say it first and explain the mechanism: examiners reward understanding more than big numbers.
* Know one figure by heart: the ladder.
