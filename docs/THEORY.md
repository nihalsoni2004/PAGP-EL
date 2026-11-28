# THEORY: everything you need to understand this project

This guide assumes you can read C++ but have never done high-performance computing (HPC).
Read it once top to bottom; the VIVA_QA file then makes much more sense.

---

## 1. The problem: N bodies pulling on each other

Newton: every star pulls on every other star. The acceleration of star *i* is

```
            N       m_j * (r_j - r_i)
a_i = G *  sum  ---------------------------
           j!=i   ( |r_j - r_i|^2 + eps^2 )^(3/2)
```

* `m_j` mass of star j, `r` positions, `G = 1` (we use "N-body units", see section 3).
* `eps` is the **softening length**. Without it two stars that pass very close give a
  force that goes to infinity and the integrator explodes. Softening replaces each star by a
  small fuzzy ball (a "Plummer" ball) of size eps. It also guarantees `r^2 + eps^2 > 0`, which is why
  our code does **not need an `if (i == j)`**: the self term has dx = dy = dz = 0, so it contributes 0.
  This matters for speed: an `if` inside the innermost loop blocks vectorisation.
* **Cost:** N targets x N sources = N^2 interactions per step. Double N, four times the work.
  That is the whole reason this is a good HPC project: the arithmetic is simple, there is a LOT of it,
  and there are many ways to make it faster.

## 2. Time stepping: leapfrog (kick-drift-kick)

We need positions over time, so we repeat small steps of length `dt`:

```
v += a * dt/2        (kick)
x += v * dt          (drift)
a  = acceleration(x) (the expensive part, once per step)
v += a * dt/2        (kick)
```

Why this and not the simple "Euler" method? Leapfrog is **symplectic**: it does not conserve the
exact energy, but its energy error stays *bounded and oscillates* instead of growing forever.
Our tests check exactly that: energy drift stays tiny (e.g. 0.001 %) over 1000 steps. Euler would slowly
gain energy and the galaxy would blow apart. Leapfrog is also *time-reversible* and needs **one**
force evaluation per step, which is the expensive part.

Conserved quantities we check (always computed in double precision):
* total energy `E = kinetic + potential` (should drift very slightly, not grow)
* total momentum `P = sum m v` (conserved *exactly* by brute force, because the force on i from j is
  the exact opposite of j from i; Barnes-Hut breaks this symmetry, so P drifts a little there)

## 3. Units and initial conditions

N-body units: `G = 1`, total mass `M = 1`, particle mass `1/N`. Initial conditions (`src/core/ic.cpp`):

| name | what | used for |
|---|---|---|
| `plummer` | a spherical star cluster in equilibrium, sampled with the Aarseth-Henon-Wielen recipe | benchmarks (default) |
| `disk` | heavy central body + exponential disk on circular orbits | pretty demo |
| `collision` | two tilted disks flying toward each other | the video, scheduling study (clustered!) |
| `uniform` | random cube, almost no velocity (cold collapse) | stress test |
| `solar` | sun + light planets on circular orbits | energy-conservation sanity test |

All use our own random generator (`rng.hpp`) so the same `--seed` gives the same galaxy on any compiler.

## 4. What is a FLOP and how we count

A FLOP is one floating point operation (+, -, x, ...). GFLOP/s = billions per second. Counting convention
(the one used in the well-known GPU Gems 3 N-body chapter): **one interaction = 20 flops**:
3 (dx,dy,dz) + 6 (r^2 + eps^2) + 5 (inverse square root, cube, times mass) + 6 (accumulate into ax,ay,az) = 20.
The exact count depends on how you count `rsqrt`; what matters is using **the same constant for every
engine** so GFLOP/s are comparable. Brute-force engines do N^2 interactions per step.
Barnes-Hut reports the interactions it *actually performed* (counted in the code), not N^2.

## 5. Hardware primer (the machine you have)

* **Core:** one processor that runs instructions. Your i5-1240P has 12 cores: 4 **P-cores** (fast, "performance")
  and 8 **E-cores** (slower, "efficiency"), 16 hardware threads in total.
* **Hyper-threading (SMT):** each P-core can run 2 threads that *share* its execution units. Two threads on one core
  are not 2x faster (typically 1.1-1.3x for compute-bound code), because the units are already busy.
* **SIMD:** one instruction works on several numbers. AVX2 registers are 256 bits = **8 floats** (or 4 doubles).
  `FMA` computes a*b+c in a single instruction (2 flops per lane).
* **Cache:** small fast memories between the core and RAM. L1 (tens of KB, ~4 cycles), L2 (~1 MB, ~14 cycles),
  L3 (shared, ~12 MB, ~40 cycles), RAM (~200+ cycles). Programs are fast when the data they need *again soon* is
  still in cache. The CPU loads data in **cache lines of 64 bytes**.
* **Memory bandwidth:** how many GB/s RAM can deliver. Shared by all cores.
* **Hybrid CPUs and WSL:** Windows decides which logical CPU a thread runs on; inside WSL we pin threads with
  `OMP_PLACES`/`OMP_PROC_BIND` so experiments are repeatable. `scripts/bench.py pcore` orders threads
  P-core, P-hyperthread, E-core to show how each kind of hardware contributes.

## 6. Data layout: AoS vs SoA ("bookshelf")

```
AoS (E0):  [x y z vx vy vz m] [x y z vx vy vz m] ...    one struct per particle
SoA (E1+): [x x x x x ...] [y y y y y ...] [z z z ...] [m m m ...]
```
To compute a force you need only x, y, z, m of the *source* j: 4 numbers out of 7. With AoS every cache line
you load is 43 % useless velocity data, and consecutive j are 28 bytes apart so SIMD loads are awkward.
With SoA the x values are contiguous: one 256-bit load brings 8 consecutive x's. Our `AlignedAllocator` aligns
arrays to 64 bytes (a cache line) so loads never straddle two lines.

## 7. SIMD and the AVX2 kernel (E4, E5)

**Auto-vectorisation (E4):** we write `#pragma omp simd reduction(+:ax,ay,az)` and promise the compiler that
iterations of the j loop are independent and the sum may be reordered; GCC then emits vector instructions.
(Without that promise it must keep the exact sequential floating-point order and cannot vectorise a sum.)
`make vec-report` saves GCC's own report of which loops it vectorised.

**Hand intrinsics (E5):** one 256-bit register holds **8 different targets i**. We loop over all sources j and
*broadcast* each source to all 8 lanes:

```
for 8 targets at once (xi,yi,zi are vectors of 8):
  for j in 0..N-1:
     dx = broadcast(x[j]) - xi   ...             (8 interactions in parallel)
     r2 = dx*dx + dy*dy + dz*dz + eps2           (3 FMAs)
     inv = rsqrt(r2)                             (hardware estimate + 1 Newton step)
     s   = m[j] * inv*inv*inv
     ax += dx*s ...                              (3 FMAs)
```
Advantage of "vector over i": no horizontal sum at the end. Targets left over when N is not a multiple of 8 are
done by a scalar tail loop (tested with N = 7, 9, 15, 17, 33).

**rsqrt + Newton:** `1/sqrt(x)` normally costs a `sqrt` plus a divide (slow, ~10-20 cycles of latency).
The CPU has `rsqrt`, a fast estimate good to ~12 bits. One Newton-Raphson step
`y' = y * (1.5 - 0.5 * x * y * y)` roughly doubles the correct bits (~23 bits, i.e. float precision).
Derivation: apply Newton's method to f(y) = 1/y^2 - x.

## 8. OpenMP (E2, E3, E4, E5, E6, E11)

OpenMP splits a `for` loop over threads: `#pragma omp parallel for`. The design rule that makes our code correct
without locks: **each thread writes only the accelerations of its own targets** (no shared write, no data race).
That is why we compute the full N x N interaction matrix instead of using Newton's third law (computing each pair
once): the half-cost trick makes two threads write the same ax[j] and needs atomics or per-thread buffers.

**Schedule** = how loop iterations are handed to threads:
* `static`: equal contiguous slices, zero overhead; bad if iterations differ in cost or cores differ in speed.
* `dynamic,c`: threads grab the next chunk of c iterations when free; balances load, costs a little per grab.
* `guided`: chunks start big and shrink.

Honest subtlety: brute-force iterations all cost the same, so schedules should *not* matter on identical cores.
They can still matter through **false sharing** (two threads writing different numbers in the same 64-byte
cache line make the line ping-pong between cores; `dynamic,1` on the acceleration arrays provokes this) and through
**P-core vs E-core speed differences**. Barnes-Hut iterations *do* cost different amounts (dense regions
open more cells), which is where `dynamic` should pay off. The schedule experiment measures all of this.

## 9. Cache blocking / tiling (E6)

For one target we stream all N sources (16 bytes each): for N = 100 000 that is 1.6 MB, bigger than L2.
With a block of 128 targets and a tile of T sources we load a tile **once into cache and reuse it for all 128
targets** before moving on. The tile should fit in L1 or L2; too small and loop overhead grows, too big and it
is evicted before reuse. `scripts/bench.py tile` sweeps T from 16 to 8192 and `make_plots.py` draws the
cache sizes on the same axis. If N is small enough that everything already fits in L2, tiling can show no gain: that is a
legitimate result and the report says so when it happens.

## 10. MPI (E7, E8, E9)

MPI = processes with *separate memories* that send messages. Our ranks run on one laptop, so this studies the
*structure* of distributed algorithms (not network speed). Particles are split into blocks by index.

* **E7 allgather:** after each drift every rank needs all positions: `MPI_Allgatherv` (everyone sends
  its block to everyone), then compute. The collective is blocking: nothing computes while it runs.
* **E8 ring with overlap:** blocks circulate around a ring. In stage s a rank computes the forces from the block it
  currently holds while `MPI_Isend/Irecv` already moves the next block. Computation hides communication. We poke
  `MPI_Testall` between compute pieces because MPI libraries often only progress large transfers when called.
  We report `comm_seconds` = time spent *waiting*; small means the overlap worked.
* **E9 hybrid:** MPI between ranks, OpenMP threads inside a rank, AVX2 kernel. Fewer ranks x more threads
  usually means less communication but more shared-memory contention; the `ranks x threads` matrix shows the trade-off.

Correctness traps we test: N not divisible by the rank count (block sizes differ by 1), ranks with **zero**
particles (N < ranks), N = 1.

## 11. Barnes-Hut (E10, E11)

Idea: a distant cluster of stars pulls almost like **one big star at the cluster's centre of mass**.
Build an **octree** (cube split into 8 sub-cubes recursively until each leaf holds one particle). For each target,
walk the tree from the root: if `cell_size / distance < theta` treat the whole cell as one mass; otherwise open it
and look at its 8 children. Work per target ~ log N, total ~ N log N instead of N^2.

* `theta = 0`: never approximate = exact brute force (our test: theta = 0.01 matches brute force to ~1e-6).
* bigger `theta`: faster, less accurate. We measure RMS force error vs theta (typically ~0.4 % at 0.5).
* Costs brute force does not have: tree build every step, pointer-chasing memory access, branches. For small N
  the AVX2 brute force wins; there is a **crossover N** that the benchmark finds.
* Momentum is no longer exactly conserved (forces are approximations, not equal and opposite). We test that
  the drift stays small.
* **Parallel build:** the 64 cells at depth 2 are sorted into buckets (O(N) counting sort); 64 sub-trees are built
  in parallel by different threads in private memory pools; a tiny serial step stitches them together.
  Serial and parallel builds give bit-identical forces (tested).

## 12. Performance metrics

* **Speedup** `S = T_baseline / T_new`. **Efficiency** `E = S / p` for p threads (1.0 = perfect).
* **Strong scaling:** fixed problem, more threads. **Weak scaling:** problem grows with threads (work per thread fixed).
* **Amdahl's law:** if a fraction `s` of the work is serial, `S(p) = 1 / (s + (1-s)/p)`; the ceiling is `1/s`.
  We fit `s` to the measured curve. (Gustafson's view: for weak scaling the serial part matters less.)
* **Roofline** (Williams, Waterman, Patterson 2009): performance <= min(peak GFLOP/s, bandwidth x arithmetic
  intensity), where intensity = flops per byte moved from memory. We *measure* both ceilings with micro-benchmarks
  (`bench_peak`: 12 independent FMA chains; `bench_stream`: triad) and plot the engines against them. N-body does
  ~20 flops per 16 bytes (or far fewer bytes once data is reused), so it sits at the compute side of the roof: the
  question is how close to the peak each engine gets. Intensity values on the plot are an *analytic model*, labelled as such.

## 13. How we measure (so numbers can be trusted)

1. 1 warm-up run (discarded), then 5 repetitions; we report **median, min, max**.
2. Every run starts from freshly initialised data (the same seed).
3. Threads pinned with `OMP_PROC_BIND` and `OMP_PLACES`.
4. Machine, compiler and commit recorded in `results/machine_info.txt` and in every CSV row.
5. Timings exclude setup and diagnostics; energy/force-error checks run outside the timed region.
6. Everything in the report is generated from the CSV files by script. No number is typed by hand.
