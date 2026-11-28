#!/usr/bin/env python3
"""Generate docs/RESULTS.md and docs/REPORT.md from results/*.csv.

Every number in those two files is computed here from the CSV files; every
sentence that interprets a number is chosen by a rule that looks at the number
(e.g. "tiling helped" vs "tiling did not help"). Experiments without a CSV are
reported as NOT MEASURED. Nothing is typed in by hand.

    python3 scripts/make_docs.py [--results results] [--docs docs]
"""
import argparse, csv, math, os, re, datetime

NAMES = {"E0": "serial_naive", "E1": "serial_opt", "E2": "omp_static", "E3": "omp_sched", "E4": "omp_simd_auto", "E5": "omp_simd_avx2",
         "E6": "omp_tiled", "E7": "mpi_allgather", "E8": "mpi_ring_overlap", "E9": "hybrid_mpi_omp", "E10": "barnes_hut_serial", "E11": "barnes_hut_omp"}
NM = "NOT MEASURED"
A = None
K = {}  # key figures for the report template


def read(name):
    p = os.path.join(A.results, name)
    return list(csv.DictReader(open(p))) if os.path.exists(p) and os.path.getsize(p) > 0 else None


def fl(x, d=float("nan")):
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


def ms(r):
    return fl(r["seconds_median"]) / fl(r["steps"]) * 1000


def num(x, p=2):
    return NM if x is None or (isinstance(x, float) and math.isnan(x)) else ("%.*f" % (p, x))


def table(head, rows):
    out = ["| " + " | ".join(head) + " |", "|" + "|".join("---" for _ in head) + "|"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out) + "\n"


def fig(name, alt):
    return "![%s](figures/%s)\n" % (alt, name) if os.path.exists(os.path.join(A.docs, "figures", name)) else "_(figure %s not generated)_\n" % name


def machine():
    d = {}
    p = os.path.join(A.results, "machine_info.txt")
    if os.path.exists(p):
        for line in open(p):
            if "=" in line and not line.startswith("#"):
                k, v = line.strip().split("=", 1); d[k] = v
    return d


# ---------------------------------------------------------------------------
def sec_machine():
    m = machine()
    if not m:
        K["cpu"] = NM
        return "## 0. Machine\n\n" + NM + ": run `python3 scripts/bench.py machine`.\n"
    K["cpu"] = m.get("Model name", NM); K["nproc"] = m.get("nproc", NM); K["commit"] = m.get("git_commit", NM)
    rows = [(k, v) for k, v in m.items()]
    return "## 0. Machine and toolchain\n\n" + table(["item", "value"], rows) + "\n_Windows power mode cannot be read from WSL: record it by hand next to this table._\n"


def sec_ladder():
    rows = read("ladder.csv")
    if not rows:
        return "## 1. Engine ladder\n\n" + NM + "\n"
    sizes = sorted({int(r["N"]) for r in rows if r["engine"] == "E0"})
    out = ["## 1. Engine ladder (all engines, same problem)\n"]
    if not sizes:
        return out[0] + NM + " (no E0 row)\n"
    N = sizes[-1]
    sel = [r for r in rows if int(r["N"]) == N and r["ic"] == "plummer"]
    sel.sort(key=lambda r: int(r["engine"][1:]))
    K["ladderN"] = N
    out.append("Problem: Plummer sphere, N = %d, float, median of the reps in the CSV. Speedup is per-step time of E0 divided by per-step time of the engine. Barnes-Hut GFLOP/s count only the interactions it really performs.\n" % N)
    out.append(table(["engine", "name", "threads", "ranks", "ms/step", "GFLOP/s", "speedup vs E0"],
                     [(r["engine"], NAMES[r["engine"]], r["threads"], r["ranks"], num(ms(r), 3), num(fl(r["gflops"])), num(fl(r["speedup_vs_E0"]), 1) + "x") for r in sel]))
    by = {r["engine"]: r for r in sel}
    for e, key in (("E1", "sp_E1"), ("E4", "sp_E4"), ("E5", "sp_E5"), ("E6", "sp_E6"), ("E7", "sp_E7"), ("E8", "sp_E8"), ("E9", "sp_E9"), ("E10", "sp_E10"), ("E11", "sp_E11"), ("E2", "sp_E2")):
        K[key] = num(fl(by[e]["speedup_vs_E0"]), 1) if e in by else NM
    K["gf_E0"] = num(fl(by["E0"]["gflops"])) if "E0" in by else NM
    K["gf_E5"] = num(fl(by["E5"]["gflops"])) if "E5" in by else NM
    K["gf_E6"] = num(fl(by["E6"]["gflops"])) if "E6" in by else NM
    obs = []
    if "E1" in by:
        s = fl(by["E1"]["speedup_vs_E0"])
        obs.append("E1 (SoA + rsqrt-style math, one thread) is %.2fx E0. %s" % (s, "A small gain: E0 is already compiled with -O2 and GCC packs parts of its arithmetic into SSE vectors, so the serial loop is limited by instruction throughput either way." if s < 1.5 else "The data layout and cheaper 1/sqrt matter a lot here."))
    if "E5" in by and "E4" in by:
        r = fl(by["E5"]["gflops"]) / max(1e-9, fl(by["E4"]["gflops"]))
        obs.append("Hand-written AVX2 (E5) delivers %.1fx the GFLOP/s of compiler auto-vectorisation (E4) at the same thread count." % r)
    if "E11" in by and "E5" in by:
        obs.append("At N=%d Barnes-Hut (E11) is %s brute-force AVX2 (E5): %.2f ms vs %.2f ms per step." % (N, "faster than" if ms(by["E11"]) < ms(by["E5"]) else "still slower than", ms(by["E11"]), ms(by["E5"])))
    big = [r for r in rows if r["engine"] in ("E10", "E11") and int(r["N"]) > N]
    if big:
        b = max(big, key=lambda r: int(r["N"]))
        obs.append("Largest size reached (only possible with the tree): N=%s with %s in %.1f ms/step; brute force at that size would need %s interactions per step." % (b["N"], b["engine"], ms(b), "{:.2e}".format(float(b["N"]) ** 2)))
    out.append("\n**What the numbers say**\n\n" + "\n".join("- " + o for o in obs) + "\n\n")
    out.append(fig("ladder_speedup.png", "engine ladder"))
    return "\n".join(out)


def sec_strong():
    rows = read("strong_scaling.csv")
    if not rows:
        return "## 2. Strong scaling\n\n" + NM + "\n"
    out = ["## 2. Strong scaling (fixed problem, more threads)\n"]
    fits = {}
    p = os.path.join(A.results, "amdahl_fit.csv")
    if os.path.exists(p):
        for r in csv.DictReader(open(p)): fits[r["engine"]] = r
    obs = []
    for e in sorted({r["engine"] for r in rows}, key=lambda x: int(x[1:])):
        rr = sorted([r for r in rows if r["engine"] == e], key=lambda r: int(r["threads"]))
        t1 = [ms(r) for r in rr if int(r["threads"]) == 1]
        if not t1: continue
        out.append("\n**%s %s, N=%s**\n" % (e, NAMES[e], rr[0]["N"]))
        out.append(table(["threads", "ms/step", "speedup", "efficiency %"], [(r["threads"], num(ms(r), 3), num(t1[0] / ms(r), 2), num(t1[0] / ms(r) / int(r["threads"]) * 100, 0)) for r in rr]))
        top = rr[-1]; S = t1[0] / ms(top)
        K["strong_%s" % e] = "%.1fx at %s threads (%.0f%% efficiency)" % (S, top["threads"], S / int(top["threads"]) * 100)
        s = fits.get(e)
        if s: K["amdahl_%s" % e] = "%.3f" % fl(s["serial_fraction"]); obs.append("%s: Amdahl fit gives a serial fraction s = %.3f, i.e. a ceiling of %sx however many threads are used." % (e, fl(s["serial_fraction"]), s["max_speedup_1_over_s"]))
        obs.append("%s reaches %.1fx with %s threads (%.0f%% parallel efficiency)." % (e, S, top["threads"], S / int(top["threads"]) * 100))
    out.append("\n**What the numbers say**\n\n" + "\n".join("- " + o for o in obs) + "\n\nThe Amdahl fit is least squares over all measured points; on a hybrid CPU the curve bends for hardware reasons (see section 4), so the fitted s lumps serial code together with slower cores and shared resources.\n\n")
    out.append(fig("strong_scaling.png", "strong scaling"))
    return "\n".join(out)


def sec_weak():
    rows = read("weak_scaling.csv")
    if not rows:
        return "## 3. Weak scaling\n\n" + NM + "\n"
    out = ["## 3. Weak scaling (work per thread constant)\n"]
    obs = []
    for e in sorted({r["engine"] for r in rows}, key=lambda x: int(x[1:])):
        rr = sorted([r for r in rows if r["engine"] == e], key=lambda r: int(r["threads"]))
        out.append("\n**%s %s** (%s)\n" % (e, NAMES[e], rr[0]["tag"]))
        out.append(table(["threads", "N", "ms/step", "efficiency T(1)/T(p)"], [(r["threads"], r["N"], num(ms(r), 3), num(ms(rr[0]) / ms(r), 2)) for r in rr]))
        obs.append("%s: weak-scaling efficiency %.2f at %s threads." % (e, ms(rr[0]) / ms(rr[-1]), rr[-1]["threads"]))
        K["weak_%s" % e] = "%.2f at %s threads" % (ms(rr[0]) / ms(rr[-1]), rr[-1]["threads"])
    out.append("\n" + "\n".join("- " + o for o in obs) + "\n\nFor Barnes-Hut the work grows like N log N, so efficiency a little below 1 is expected even on perfect hardware.\n\n")
    out.append(fig("weak_scaling.png", "weak scaling"))
    return "\n".join(out)


def sec_pcore():
    rows = read("pcore_ecore.csv")
    if not rows:
        return "## 4. P-core / E-core experiment\n\n" + NM + "\n"
    out = ["## 4. Hybrid CPU: P-cores, hyper-threads, E-cores\n"]
    topo = os.path.join(A.results, "pcore_topology.txt")
    if os.path.exists(topo): out.append("```\n" + open(topo).read().strip() + "\n```\n")
    for tag, label in (("order=P-PHT-E", "static"), ("order=P-PHT-E;dynamic", "dynamic,1")):
        rr = sorted([r for r in rows if r["tag"] == tag], key=lambda r: int(r["threads"]))
        if not rr: continue
        out.append("\n**schedule: %s**\n" % label)
        out.append(table(["threads", "ms/step", "speedup", "marginal gain vs previous thread"],
                         [(r["threads"], num(ms(r), 3), num(ms(rr[0]) / ms(r), 2), num((ms(rr[i - 1]) / ms(r) - 1) * 100, 0) + " %" if i else "-") for i, r in enumerate(rr)]))
        K["pcore_%s_max" % label[:3]] = "%.1fx at %s threads" % (ms(rr[0]) / ms(rr[-1]), rr[-1]["threads"])
    out.append("\nThreads are placed in the order P-core (first thread of each core), then the hyper-thread sibling of each P-core, then E-cores. Reading the marginal-gain column shows where each new kind of hardware starts to pay less: a hyper-thread shares the execution units of its sibling, an E-core is a slower core.\n\n")
    out.append(fig("pcore_ecore.png", "P/E core scaling"))
    return "\n".join(out)


def sec_sched():
    rows = read("schedule_study.csv")
    if not rows:
        return "## 5. OpenMP schedule study\n\n" + NM + "\n"
    out = ["## 5. OpenMP schedule study\n"]; obs = []
    for e in ("E3", "E11"):
        for ic in ("uniform", "collision"):
            rr = [r for r in rows if r["engine"] == e and r["ic"] == ic]
            if not rr: continue
            out.append("\n**%s %s, IC=%s, N=%s**\n" % (e, NAMES[e], ic, rr[0]["N"]))
            best = min(rr, key=ms); worst = max(rr, key=ms)
            out.append(table(["schedule", "chunk", "ms/step"], [(r["sched"], r["chunk"] if r["sched"] != "static" else "-", num(ms(r), 3)) for r in rr]))
            spread = ms(worst) / ms(best)
            obs.append("%s/%s: best = %s,%s (%.3f ms), worst = %s,%s (%.3f ms); spread %.2fx%s" % (e, ic, best["sched"], best["chunk"], ms(best), worst["sched"], worst["chunk"], ms(worst), spread,
                       " - differences are within normal measurement noise, i.e. the schedule does not matter for this workload." if spread < 1.05 else "."))
            K["sched_%s_%s" % (e, ic)] = "best %s,%s; spread %.2fx" % (best["sched"], best["chunk"], spread)
    out.append("\n**What the numbers say**\n\n" + "\n".join("- " + o for o in obs) + "\n\nBrute force does identical work for every target, so schedules can only differ through (a) overhead (dynamic,1 hands out one target at a time), (b) false sharing on the acceleration arrays when tiny chunks of neighbouring targets go to different cores, and (c) unequal core speed on a hybrid CPU. Barnes-Hut cost per target depends on local density, so there a clustered IC (collision) is where dynamic scheduling is expected to matter.\n\n")
    out.append(fig("schedule_study.png", "schedule study"))
    return "\n".join(out)


def sec_simd():
    rows, fl_rows = read("simd_study.csv"), read("flag_study.csv")
    out = ["## 6. SIMD and compiler study\n"]
    if not rows and not fl_rows:
        return out[0] + NM + "\n"
    obs = []
    if rows:
        rr = [r for r in rows if r["tag"] == "engines_1thread"]
        out.append("One thread, N=%s:\n" % (rr[0]["N"] if rr else "?"))
        out.append(table(["engine", "name", "GFLOP/s"], [(r["engine"], NAMES[r["engine"]], num(fl(r["gflops"]))) for r in rr]))
        g = {r["engine"]: fl(r["gflops"]) for r in rr}
        if "E5" in g and "E1" in g: K["simd_E5_over_E1"] = "%.1f" % (g["E5"] / g["E1"]); obs.append("Hand AVX2 is %.1fx the scalar E1 on one thread (ideal for 8 float lanes: 8x, minus the rsqrt Newton step and broadcast loads)." % (g["E5"] / g["E1"]))
        if "E4" in g and "E1" in g: K["simd_E4_over_E1"] = "%.2f" % (g["E4"] / g["E1"]); obs.append("Compiler auto-vectorisation (E4) is %.2fx E1." % (g["E4"] / g["E1"]))
    if fl_rows:
        out.append("\nCompiler flag study (one thread):\n")
        flags = list(dict.fromkeys(r["tag"] for r in fl_rows))
        out.append(table(["flags", "E1 GFLOP/s", "E4 GFLOP/s"], [(f, num(fl(next((r["gflops"] for r in fl_rows if r["engine"] == "E1" and r["tag"] == f), "nan"))), num(fl(next((r["gflops"] for r in fl_rows if r["engine"] == "E4" and r["tag"] == f), "nan")))) for f in flags]))
        e1 = {r["tag"]: fl(r["gflops"]) for r in fl_rows if r["engine"] == "E1"}
        if len(e1) >= 2:
            lo, hi = min(e1, key=e1.get), max(e1, key=e1.get)
            obs.append("For E1 the slowest flag set is `%s` (%.2f GFLOP/s) and the fastest is `%s` (%.2f GFLOP/s): %.1fx." % (lo, e1[lo], hi, e1[hi], e1[hi] / e1[lo]))
            K["flags_range"] = "%.1fx between `%s` and `%s`" % (e1[hi] / e1[lo], lo, hi)
    vp = os.path.join(A.results, "vec_report.txt")
    obs.append("Compiler vectorisation report: " + ("saved in `results/vec_report.txt`." if os.path.exists(vp) else "not saved (run `make vec-report`)."))
    out.append("\n**What the numbers say**\n\n" + "\n".join("- " + o for o in obs) + "\n\n" + fig("simd_study.png", "SIMD study"))
    return "\n".join(out)


def sec_tile():
    rows = read("tile_sweep.csv")
    if not rows:
        return "## 7. Cache tiling sweep\n\n" + NM + "\n"
    out = ["## 7. Cache tiling sweep (E6)\n"]; obs = []
    for (n, t) in sorted({(int(r["N"]), int(r["threads"])) for r in rows}):
        rr = sorted([r for r in rows if r["engine"] == "E6" and int(r["N"]) == n and int(r["threads"]) == t], key=lambda r: int(r["tile"]))
        base = [r for r in rows if r["engine"] == "E5" and int(r["N"]) == n and int(r["threads"]) == t]
        if not rr: continue
        out.append("\n**N=%d, %d thread(s)**" % (n, t) + (" - untiled E5: %.2f GFLOP/s\n" % fl(base[0]["gflops"]) if base else "\n"))
        out.append(table(["tile (particles)", "tile bytes", "GFLOP/s"], [(r["tile"], int(r["tile"]) * 16, num(fl(r["gflops"]))) for r in rr]))
        best = max(rr, key=lambda r: fl(r["gflops"]))
        if base:
            gain = (fl(best["gflops"]) / fl(base[0]["gflops"]) - 1) * 100
            obs.append("N=%d, %d thr: best tile = %s particles (%s KiB): %.2f GFLOP/s, %+.1f %% vs untiled E5. %s" % (n, t, best["tile"], int(best["tile"]) * 16 / 1024, fl(best["gflops"]), gain,
                       "Tiling gives no meaningful gain here: the source arrays (16 bytes x N) already fit in a cache level that feeds the kernel fast enough." if abs(gain) < 5 else ("Tiling helps." if gain > 0 else "Tiling hurts: loop overhead and extra accumulator traffic outweigh the cache benefit.")))
            K["tile_best_%d_%d" % (n, t)] = "%s particles, %+.1f%%" % (best["tile"], gain)
    out.append("\n**What the numbers say**\n\n" + "\n".join("- " + o for o in obs) + "\n\n" + fig("tile_sweep.png", "tile sweep"))
    return "\n".join(out)


def sec_mpi():
    rows = read("mpi_study.csv")
    if not rows:
        return "## 8. MPI study\n\n" + NM + (" (see results/mpi_study.NOTE.txt)" if os.path.exists(os.path.join(A.results, "mpi_study.NOTE.txt")) else "") + "\n"
    out = ["## 8. MPI and hybrid MPI x OpenMP\n"]
    mat = [r for r in rows if r["tag"] == "matrix"]
    out.append("Hybrid E9, N=%s. Rows were run as ring then allgather for each ranks x threads split.\n" % (mat[0]["N"] if mat else "?"))
    out.append(table(["ranks x threads", "ring ms/step", "ring comm wait ms", "allgather ms/step", "allgather comm ms"],
                     [("%sx%s" % (a["ranks"], a["threads"]), num(ms(a), 3), num(fl(a["comm_seconds"]) / fl(a["steps"]) * 1000, 3), num(ms(b), 3), num(fl(b["comm_seconds"]) / fl(b["steps"]) * 1000, 3)) for a, b in zip(mat[0::2], mat[1::2])]))
    obs = []
    if mat:
        best = min(mat, key=ms); K["mpi_best"] = "%sx%s (%s) at %.2f ms/step" % (best["ranks"], best["threads"], "ring" if best in mat[0::2] else "allgather", ms(best))
        obs.append("Fastest hybrid configuration: %s." % K["mpi_best"])
    out.append("\nPure MPI, one thread per rank:\n")
    for tag in ("blocking", "ring_overlap"):
        rr = sorted([r for r in rows if r["tag"] == tag], key=lambda r: int(r["ranks"]))
        if rr:
            out.append("**%s** (%s)\n" % (tag, "E7" if tag == "blocking" else "E8"))
            out.append(table(["ranks", "ms/step", "comm wait ms/step"], [(r["ranks"], num(ms(r), 3), num(fl(r["comm_seconds"]) / fl(r["steps"]) * 1000, 3)) for r in rr]))
    b = {int(r["ranks"]): r for r in rows if r["tag"] == "blocking"}; g = {int(r["ranks"]): r for r in rows if r["tag"] == "ring_overlap"}
    common = sorted(set(b) & set(g))
    if common:
        r = common[-1]
        obs.append("At %d ranks the ring version waits %.3f ms/step for communication against %.3f ms/step for the blocking allgather." % (r, fl(g[r]["comm_seconds"]) / fl(g[r]["steps"]) * 1000, fl(b[r]["comm_seconds"]) / fl(b[r]["steps"]) * 1000))
    obs.append("All ranks run on ONE machine, so MPI traffic goes through shared memory: this measures the algorithmic structure (overlap, partitioning), not cluster network behaviour. MPI ranks are oversubscribed with `--oversubscribe` and `--bind-to none`.")
    out.append("\n**What the numbers say**\n\n" + "\n".join("- " + o for o in obs) + "\n\n" + fig("mpi_study.png", "MPI study"))
    return "\n".join(out)


def sec_bh():
    out = ["## 9. Barnes-Hut: crossover and accuracy\n"]
    rows = read("bh_crossover.csv")
    if rows:
        ns = sorted({int(r["N"]) for r in rows})
        def t(e, n):
            rr = [r for r in rows if r["engine"] == e and int(r["N"]) == n]
            return ms(rr[0]) if rr else float("nan")
        out.append(table(["N", "E5 brute ms/step", "E10 BH serial ms", "E11 BH OpenMP ms"], [(n, num(t("E5", n), 2), num(t("E10", n), 2), num(t("E11", n), 2)) for n in ns]))
        cross = next((n for n in ns if not math.isnan(t("E5", n)) and not math.isnan(t("E11", n)) and t("E11", n) < t("E5", n)), None)
        crossS = next((n for n in ns if not math.isnan(t("E5", n)) and not math.isnan(t("E10", n)) and t("E10", n) < t("E5", n)), None)
        K["crossover_E11"] = str(cross) if cross else "none in the measured range"
        K["crossover_E10"] = str(crossS) if crossS else "none in the measured range"
        out.append("\n- Parallel tree (E11, theta=0.5) overtakes parallel brute-force AVX2 (E5) %s.\n- Serial tree (E10) overtakes E5 %s.\n" % ("at N = %d" % cross if cross else "nowhere in the measured range", "at N = %d" % crossS if crossS else "nowhere in the measured range"))
        out.append("\nBrute force is hard to beat for small N because E5 runs near the machine's compute peak while a tree walk has irregular memory access and branches; the tree's N log N growth wins once N is large enough.\n")
        out.append(fig("bh_crossover.png", "BH crossover"))
    else:
        out.append(NM + " (crossover)\n")
    th = read("bh_theta.csv")
    if th:
        rr = sorted([r for r in th if r["engine"] == "E11"], key=lambda r: fl(r["theta"]))
        br = [r for r in th if r["engine"] == "E5"]
        out.append("\n**Accuracy vs theta** (N=%s; error = RMS relative force error vs exact sum)\n" % rr[0]["N"])
        out.append(table(["theta", "ms/step", "RMS force error %", "speedup vs brute (same threads)"], [(r["theta"], num(ms(r), 3), num(fl(r["force_rms_error_pct"]), 3), num(ms(br[0]) / ms(r), 1) + "x" if br else NM) for r in rr]))
        pick = [r for r in rr if fl(r["force_rms_error_pct"]) < 1.0]
        if pick:
            p = max(pick, key=lambda r: fl(r["theta"]))
            K["theta_1pct"] = "theta=%s (error %.2f%%, %.3f ms/step)" % (p["theta"], fl(p["force_rms_error_pct"]), ms(p))
        out.append("\n" + fig("bh_accuracy.png", "BH accuracy"))
    else:
        out.append(NM + " (theta sweep)\n")
    return "\n".join(out)


def sec_roof():
    ce, pts = read("roofline_ceilings.csv"), read("roofline_points.csv")
    if not ce:
        return "## 10. Roofline\n\n" + NM + "\n"
    out = ["## 10. Roofline\n", table(["kind", "threads", "value", "unit"], [(r["kind"], r["threads"], r["value"], r["unit"]) for r in ce])]
    peak = {int(r["threads"]): fl(r["value"]) for r in ce if r["kind"] == "peak_flops"}
    bw = {int(r["threads"]): fl(r["value"]) for r in ce if r["kind"] == "stream_triad"}
    if pts and peak:
        tmax = max(peak)
        out.append("\nEngine points (measured with the same harness):\n")
        out.append(table(["engine", "threads", "GFLOP/s", "% of measured peak at that thread count"], [(r["engine"], r["threads"], num(fl(r["gflops"])), num(fl(r["gflops"]) / peak[int(r["threads"])] * 100, 0) + " %" if int(r["threads"]) in peak else NM) for r in pts]))
        for r in pts:
            if r["engine"] == "E5" and int(r["threads"]) == tmax:
                K["roof_E5_pct"] = "%.0f%%" % (fl(r["gflops"]) / peak[tmax] * 100)
    K["peak_1"] = num(peak.get(1)); K["peak_max"] = num(peak.get(max(peak))) if peak else NM
    K["bw_max"] = num(bw.get(max(bw))) if bw else NM
    out.append("\nArithmetic intensity is an **analytic model** (not measured): 20 flops per interaction divided by the bytes streamed per interaction if the sources came from DRAM: E0 28 B (AoS), E1 16 B, E5 16 B / 8 targets, E6 16 B / iblock. N-body has a huge flop count per byte moved, so every engine sits on the compute side of the roof; the question the plot answers is *how close to the compute roof* each one gets.\n\n" + fig("roofline.png", "roofline"))
    return "\n".join(out)


def sec_perf():
    rows = read("perf_counters.csv")
    note = os.path.join(A.results, "perf_counters.NOTE.txt")
    if not rows:
        return "## 11. Hardware counters\n\n" + NM + (": " + open(note).read().strip() if os.path.exists(note) else "") + "\n"
    return "## 11. Hardware counters (perf stat, one thread, N=%s)\n\n" % rows[0]["N"] + table(["engine", "instructions", "cycles", "IPC", "cache misses", "cache refs"], [(r["engine"], r["instructions"], r["cycles"], num(fl(r["IPC"])), r["cache_misses"], r["cache_references"]) for r in rows]) + "\n" + fig("perf_counters.png", "perf counters")


def sec_prec():
    rows = read("precision_study.csv")
    if not rows:
        return "## 12. float vs double\n\n" + NM + "\n"
    out = ["## 12. float vs double\n", table(["engine", "precision", "GFLOP/s", "energy drift %", "momentum drift %"], [(r["engine"], r["tag"], num(fl(r["gflops"])), "%.3g" % fl(r["energy_drift_pct"]), "%.3g" % fl(r["momentum_drift_pct"])) for r in rows])]
    g = {(r["engine"], r["tag"]): fl(r["gflops"]) for r in rows}
    obs = []
    for e in ("E1", "E5"):
        if (e, "float") in g and (e, "double") in g:
            obs.append("%s: float is %.2fx faster than double." % (e, g[(e, "float")] / g[(e, "double")])); K["prec_%s" % e] = "%.2f" % (g[(e, "float")] / g[(e, "double")])
    pe = read("precision_error.csv")
    if pe:
        v = fl(pe[0]["max_pos_error_float_vs_double_rel_rms"]); K["prec_err"] = "%.1e" % v
        obs.append("After %s steps with N=%s the largest position difference between the float and double runs is %.2e of the system size (relative to RMS radius) - chaotic N-body dynamics amplify rounding differences with time." % (pe[0]["steps"], pe[0]["N"], v))
    out.append("\n" + "\n".join("- " + o for o in obs) + "\n\n" + fig("precision_study.png", "precision"))
    return "\n".join(out)


def sec_tests():
    p = os.path.join(A.results, "tests.txt")
    if not os.path.exists(p):
        return "## 13. Validation test output\n\n" + NM + ": run `make test` and save the output (`make test | tee results/tests.txt`).\n"
    return "## 13. Validation test output\n\n```\n" + open(p).read().strip() + "\n```\n"


# ---------------------------------------------------------------------------
def main():
    global A
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default=os.path.join(root, "results")); ap.add_argument("--docs", default=os.path.join(root, "docs"))
    A = ap.parse_args()
    secs = [sec_machine, sec_ladder, sec_strong, sec_weak, sec_pcore, sec_sched, sec_simd, sec_tile, sec_mpi, sec_bh, sec_roof, sec_perf, sec_prec, sec_tests]
    body = [fn() for fn in secs]
    head = "# RESULTS (generated)\n\n_Generated %s by `scripts/make_docs.py` from `results/*.csv`. Do not edit by hand: re-run `make docs`. Anything that was not run says **%s**._\n\n" % (datetime.date.today().isoformat(), NM)
    open(os.path.join(A.docs, "RESULTS.md"), "w").write(head + "\n\n".join(body) + "\n")
    tpl = os.path.join(A.docs, "REPORT.template.md")
    if os.path.exists(tpl):
        t = open(tpl).read()
        t = re.sub(r"\{\{(\w+)\}\}", lambda m: str(K.get(m.group(1), NM)), t)
        t = t.replace("{{RESULTS_BODY}}", "\n\n".join(body))
        t = t.replace("{{DATE}}", datetime.date.today().isoformat())
        open(os.path.join(A.docs, "REPORT.md"), "w").write(t)
    print("wrote docs/RESULTS.md%s; key figures resolved: %d" % (" and docs/REPORT.md" if os.path.exists(tpl) else "", len(K)))


if __name__ == "__main__":
    main()
