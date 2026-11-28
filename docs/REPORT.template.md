# NBodyForge: Parallel N-body Gravity Simulation on a Hybrid-Core Laptop

**Course project report** &nbsp;|&nbsp; generated {{DATE}} &nbsp;|&nbsp; code version `{{commit}}`
**Machine:** {{cpu}} ({{nproc}} logical CPUs), Windows 11 + WSL2 Ubuntu

> This report is produced by `scripts/make_docs.py`. Every number below is read from `results/*.csv`;
> items that were not run say **NOT MEASURED**. Fill in your name, course and supervisor above before submission.

## Abstract

We implement a softened-gravity N-body simulator with leapfrog integration and twelve interchangeable engines:
a naive serial baseline, an optimised serial version, OpenMP variants, compiler- and hand-vectorised (AVX2) kernels,
cache-tiled kernels, MPI and hybrid MPI x OpenMP versions, and a Barnes-Hut octree code. All engines are validated against
the baseline (positions, energy, momentum, force error, edge cases). On the test machine the hand-vectorised AVX2 engine reaches
{{gf_E5}} GFLOP/s against {{gf_E0}} GFLOP/s for the baseline at N = {{ladderN}}, a speedup of **{{sp_E5}}x**; with tiling {{sp_E6}}x.
Strong scaling of the AVX2 engine reaches {{strong_E5}}. The Barnes-Hut engine overtakes parallel brute force at
N = {{crossover_E11}} and makes the largest tested problem sizes (section 9) feasible. A live WebGL demo and a recorded video show the simulations.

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

{{RESULTS_BODY}}

## 5. Discussion

**Where the speed comes from.** Using the measured ladder: SIMD (E4 {{sp_E4}}x, E5 {{sp_E5}}x) and threads (E2 {{sp_E2}}x) are the big steps, the serial rewrite E1 gives {{sp_E1}}x.
SIMD on one thread: E5 is {{simd_E5_over_E1}}x E1; auto-vectorisation (E4) is {{simd_E4_over_E1}}x E1. Compiler flags alone span {{flags_range}}.

**Scaling.** Strong scaling: E2 {{strong_E2}}; E5 {{strong_E5}}; E11 {{strong_E11}}. Amdahl serial fraction fits: E5 s = {{amdahl_E5}}, E11 s = {{amdahl_E11}}.
Weak scaling efficiency: E5 {{weak_E5}}; E11 {{weak_E11}}. On this hybrid CPU the curve is shaped by hardware: maximum speed-up with the P-core-first thread order and the
static schedule is {{pcore_sta_max}}, with a dynamic schedule {{pcore_dyn_max}} (section 4 of the results).

**Memory and caches.** Best tile for N = 20 000 on one thread: {{tile_best_20000_1}}. Measured compute peak {{peak_1}} GFLOP/s (1 thread) and {{peak_max}} GFLOP/s (all threads), memory bandwidth
{{bw_max}} GB/s; E5 with all threads attains {{roof_E5_pct}} of the measured peak.

**Distributed memory.** Best hybrid configuration: {{mpi_best}}. (Single machine: structure, not network.)

**Algorithm.** Barnes-Hut crossover: parallel tree N = {{crossover_E11}}, serial tree N = {{crossover_E10}}. Largest theta with error below 1 %: {{theta_1pct}}.

**Precision.** float is {{prec_E1}}x (E1) and {{prec_E5}}x (E5) faster than double; the maximum float-vs-double position difference after the check run is {{prec_err}} (relative to system size).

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
