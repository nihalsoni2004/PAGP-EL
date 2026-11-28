# VIVA Q&A: 55 questions you may be asked, with answers

Answers refer to this project. Where an answer depends on *your measured numbers*, open `docs/RESULTS.md`
(generated from your CSV files) and quote those, not numbers from memory.

## A. The problem and the physics

**1. What problem does the project solve?**
Simulating N stars that attract each other (Newtonian gravity), and making that simulation fast on one laptop by
stacking optimisations: data layout, SIMD, threads, cache blocking, MPI, and a better algorithm (Barnes-Hut).

**2. Why is the direct method O(N^2)?**
Every one of N stars needs the pull from every other star: N x N pair interactions per step. Doubling N quadruples the work.

**3. What is softening and why do we need it?**
`eps` is added inside the distance: `r^2 + eps^2`. It stops the force blowing up for close encounters (which would
force impossibly small timesteps), models each star as a fuzzy ball, and makes the self-interaction exactly zero without an `if`.
It does change physics at distances ~eps, so it is documented and the same in all engines.

**4. Why leapfrog and not Euler or RK4?**
Leapfrog is symplectic and time-reversible: energy error stays bounded and oscillates, instead of drifting. It needs one force
evaluation per step (RK4 needs four). Our tests show ~1e-3 % energy drift over 1000 steps.

**5. What is conserved and how did you check it?**
Energy (bounded drift), linear momentum (exactly in brute force, up to rounding), centre of mass. `test_all` checks energy and
momentum for every engine. Barnes-Hut breaks action-reaction symmetry, so its momentum drifts slightly; that has a separate,
looser documented limit.

**6. Why do float results differ from double?**
Different rounding. N-body dynamics is chaotic: tiny differences grow with time. So we compare long runs only in
double (1000 steps, tolerance 1e-6) and short runs in float (50 steps, 1e-3). The precision study reports the measured difference.

**7. What does "20 flops per interaction" mean? Is it exact?**
It is a convention (3 differences, 6 for r^2+eps^2, 5 for rsqrt/cube/times mass, 6 for accumulation). The exact count depends on how
rsqrt is counted. We use the same constant everywhere so GFLOP/s are comparable between engines; absolute values are "convention GFLOP/s".

## B. Memory, layout, caches

**8. What is the difference between AoS and SoA and why does it matter?**
AoS keeps all fields of one particle together; SoA keeps each field in its own array. Force computation needs only x,y,z,m of the
source: SoA loads 4 contiguous arrays that SIMD can read 8 at a time and wastes no cache-line space on velocities.

**9. What is a cache line and what is false sharing?**
Cache line = 64-byte unit moved between memory and cache. False sharing: two threads write different variables in the same line, so the
line bounces between their caches. It can happen on `ax[i]` when neighbouring targets go to different threads (e.g. `dynamic,1`).

**10. Why did you align memory to 64 bytes?**
So SIMD loads never straddle two cache lines, and arrays start on a line boundary. `std::aligned_alloc(64)` through a custom allocator.

**11. What is cache blocking (tiling) and did it help in your results?**
Process a block of targets against a tile of sources that stays in cache, so each source is loaded once per block instead of once per
target. Whether it helped is an *empirical* answer: see section 7 of RESULTS.md (best tile and gain %). If the gain is ~0, the explanation is that the
source arrays already fit in L2 at that N, so there is little traffic left to save. Gains appear when 16*N bytes exceeds the cache.

**12. How did you choose the tile size?**
Not by guessing: `bench.py tile` sweeps 16..8192 particles and the plot marks L1/L2/L3 sizes (16 bytes per particle).

**13. Is N-body memory-bound or compute-bound?**
Compute-bound: ~20 flops per interaction against 16 bytes of source data that are reused by many targets. The roofline plot puts every engine on the
compute side; E5/E6 are compared against the *measured* FMA peak.

## C. SIMD

**14. What is SIMD / AVX2 / FMA?**
Single Instruction Multiple Data: one instruction on a vector. AVX2 = 256-bit registers (8 floats). FMA = fused multiply-add, a*b+c in one instruction.

**15. Auto-vectorisation (E4) vs intrinsics (E5)?**
`#pragma omp simd` lets the compiler vectorise, but it chooses the strategy (vector over j, with a horizontal reduction at the end).
E5 vectorises over i (8 targets per register, sources broadcast): no horizontal sum, we control the rsqrt. The measured ratio E5/E4 is in the SIMD section of RESULTS.md.

**16. Why can't GCC vectorise the plain loop (E1/E2) at -O3?**
The sum `ax += ...` is a floating-point reduction; vectorising reorders additions and changes rounding, which the compiler may not do without
permission (`-ffast-math` or `omp simd reduction`). The flag study shows what happens with `-ffast-math`.

**17. What is rsqrt + Newton-Raphson?**
Hardware gives a fast 1/sqrt estimate (~12 bits). One step `y*(1.5-0.5*x*y^2)` brings it to ~23 bits. Cheaper than sqrt then divide. E0 keeps sqrt + divide as the naive baseline.

**18. What happens when N is not a multiple of 8?**
The vector loop handles groups of 8 targets; leftovers go through a scalar tail loop. Tested for N = 7, 9, 15, 17, 33.

**19. Why is E1 (serial_opt) not much faster than E0 in your results?**
Check the ladder table. Both loops are limited by instruction throughput of scalar code; E0 is compiled with -O2 and GCC already packs some
arithmetic into 16-byte SSE vectors. The big jump comes with real 8-wide SIMD (E5) and threads. Reporting a modest E1 gain is honest; an unrealistically slow baseline (-O0) would inflate all speedups.

**20. What would AVX-512 change?** 
16 floats per register: up to 2x the arithmetic per instruction. The i5-1240P has AVX2 but no AVX-512, so it is not used; the code is structured so the lane width is one constant (`Simd<T>::W`).

## D. OpenMP

**21. Where could data races occur and how did you avoid them?**
Only in writes to ax/ay/az. Each thread owns disjoint targets and accumulates in local registers, writing once. We therefore do not use Newton's third law.

**22. Why not exploit Newton's third law to halve the work?**
Each pair would update two targets, which may belong to different threads: needs atomics or per-thread accumulation arrays plus a reduction. For
the sizes here the simple race-free version with full SIMD is faster and simpler.

**23. static vs dynamic vs guided?**
Static: fixed equal slices, no overhead. Dynamic: grab chunks at runtime, balances uneven work, costs overhead. Guided: shrinking chunks.

**24. Did the schedule matter in your results?**
See section 5 of RESULTS.md; it states the best/worst spread for brute force (uniform work, so little expected) and Barnes-Hut (uneven work, on clustered initial conditions). Explain whichever result the data show using: iteration cost differences, scheduling overhead, false sharing, P/E core speed.

**25. What does `OMP_PROC_BIND` / `OMP_PLACES` do?**
They pin threads to cores so runs are repeatable and so we control *which* cores are used (P-cores first, then hyper-thread siblings, then E-cores).

**26. Why does scaling bend after 4 and after 8 threads?**
On the i5-1240P threads 1-4 land on separate P-cores, 5-8 on their hyper-thread siblings (share execution units: small gain), 9-16 on slower E-cores. The `pcore` experiment prints the marginal gain per added thread.

**27. What is Amdahl's law and what serial fraction did you measure?**
`S(p) = 1/(s + (1-s)/p)`. We fit s by least squares (`results/amdahl_fit.csv`). For brute force the serial part is tiny (leapfrog update + setup); for Barnes-Hut the tree-build bucket sort is serial. On a hybrid CPU the fit also absorbs slower cores, which we state.

**28. Strong vs weak scaling?**
Strong: same problem, more threads. Weak: problem grows with threads so work per thread is constant. For brute force N must grow as sqrt(threads) to keep work/thread constant.

**29. What is the OpenMP `reduction` clause?**
Each thread gets a private copy of a variable, and the copies are combined at the end. We use it for sums such as the interaction counter in Barnes-Hut and the energy in diagnostics.

## E. MPI

**30. What is MPI and how does it differ from OpenMP?**
Separate processes with separate memory exchanging messages (distributed memory) vs threads sharing memory. MPI scales across machines.

**31. Explain E7.**
Each rank owns a block of targets, after every drift all positions are shared with `MPI_Allgatherv`, then each rank computes its targets. Simple; communication is blocking.

**32. Explain E8 and "overlap".**
Blocks of particles circulate around a ring. While the rank computes with the block it holds, the next block is already in flight (`Isend/Irecv`). We call `MPI_Testall` between compute pieces to make the library progress the transfer. We measure the time spent *waiting* to see how much was hidden.

**33. What is E9 and why hybrid?**
MPI between ranks and OpenMP threads inside each rank. Fewer ranks means fewer/larger messages; the ranks x threads matrix finds the sweet spot.

**34. Your MPI runs are on one laptop. What do they prove?**
The correctness and structure of the algorithms, and the overhead of the MPI library through shared memory. They do **not** predict cluster network behaviour; the report says so.

**35. How do you handle N not divisible by the number of ranks, or N < ranks?**
Block sizes differ by at most one (`Partition::make`); ranks with zero particles still take part in all collective calls. Tested with N = 300, 37, 3, 1 and 1/2/4 ranks.

**36. Can MPI deadlock in your ring?**
No: each stage posts a receive and a send non-blocking, computes, then waits on both; message tags equal the stage number. With P = 1 no messages are sent.

## F. Barnes-Hut

**37. Explain Barnes-Hut in two sentences.**
Group distant stars into cells and replace each group by one mass at its centre of mass when `cell_size/distance < theta`. A tree makes the lookup O(log N) per star, total O(N log N).

**38. What does theta control? What did you measure?**
Accuracy vs speed. theta = 0 is exact; larger theta is faster but less accurate. Section 9 of RESULTS.md lists time and RMS force error for each theta, and the theta that stays below 1 % error.

**39. Why does brute force win for small N?**
AVX2 brute force runs near the machine's peak with perfectly regular memory access; the tree adds build cost, branches and pointer chasing. The crossover N is measured (bh_crossover).

**40. How is the tree built in parallel?**
Particles are bucket-sorted into the 64 depth-2 cells (serial O(N) counting sort); 64 independent sub-trees are built by different threads in private memory pools; the pools are concatenated with index offsets and the top 9 nodes finished serially.

**41. Why does Barnes-Hut break momentum conservation?**
The force on i from a cell and the force on cell members from i are not computed as exact opposites. Drift is small and tested (< 5 % of sum m|v|, observed far less).

**42. How did you validate Barnes-Hut?**
RMS force error vs brute force at four thetas against fixed limits; theta = 0.01 reproduces brute force; energy/momentum over 50 steps; serial and parallel tree forces are bit-identical.

## G. Measurement and analysis

**43. How do you make timings trustworthy?**
Warm-up discarded, 5 reps, median/min/max, fixed seed, pinned threads, recorded machine info and git commit in every row, diagnostics outside the timed region.

**44. Why median instead of mean?**
A single slow outlier (OS interrupt, thermal event) would distort the mean; the median ignores it. min/max show the spread.

**45. What is the roofline model?**
Attainable GFLOP/s <= min(peak compute, bandwidth x intensity). We measure peak with 12 independent FMA chains and bandwidth with STREAM triad.

**46. Your roofline intensity is "modelled". Is that cheating?**
It is labelled as an analytic model (flops per byte if sources stream from memory). We did not measure memory traffic (perf counters are unavailable in WSL2); the measured part is the GFLOP/s and the ceilings.

**47. Why are `perf` counters missing?**
WSL2 usually has no access to hardware performance counters. The script detects this, writes a note and the report says NOT MEASURED. We do not invent numbers.

**48. float vs double speed?**
AVX2 holds 8 floats but 4 doubles, and double moves twice the bytes, so about 2x slower is expected; the measured ratio is in section 12.

**49. What limits your best speedup?**
Compare E5/E6 GFLOP/s against the measured peak (roofline section: percent of peak). Remaining gap: rsqrt Newton step and broadcasts are extra instructions beyond the 20-flop count, hybrid cores, shared L3.

## H. Software engineering and honesty

**50. How do you know the code is correct?**
66 float checks + the same suite in double + MPI tests with 1, 2, 4 ranks + a WebSocket smoke test. They compare every engine to the naive reference, check conservation laws, determinism and edge cases.

**51. What would you do with more time?**
GPU implementation (CUDA kernel is sketched and verified in the simulator), a Morton-ordered tree with a fully parallel build, 2-particle-at-once register blocking, adaptive timesteps, a fast multipole method.

**52. Which parts did you *not* measure and why?**
Anything marked NOT MEASURED in RESULTS.md: e.g. hardware counters (WSL2), GPU (no GPU), cluster networking (one machine). See ATTRIBUTION.md and ARCHITECTURE.md section 8.

**53. What is the single most important lesson?**
Performance work is empirical: layout and vectorisation gave the biggest single-core jump, parallelism added a factor limited by the hardware (P/E cores), and a better algorithm wins only above a crossover N. Every claim needs a measurement.

**54. How would results change on a server CPU?**
More identical cores (no P/E asymmetry), wider SIMD (AVX-512), larger caches: tiling and MPI studies would show different optima; the code structure stays.

**55. Which result surprised you?**
Answer from your own RESULTS.md. Typical candidates: how modest the serial E0 -> E1 step is, how much hyper-threads add (little), or whether tiling helped. Quote the number and the mechanism.
