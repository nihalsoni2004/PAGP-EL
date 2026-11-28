#!/usr/bin/env python3
"""Generate every figure from the CSV files in results/ (and ONLY from them).

    python3 scripts/make_plots.py [--results results] [--figures docs/figures]

If a CSV is missing the corresponding figure is skipped and reported as
"not measured" -- no placeholder data is ever drawn.
"""
import argparse, csv, math, os, re, sys
from collections import defaultdict
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

plt.rcParams.update({"font.size": 14, "axes.titlesize": 17, "axes.labelsize": 15, "legend.fontsize": 12,
                     "figure.figsize": (11, 6.5), "axes.grid": True, "grid.alpha": 0.3,
                     "axes.spines.top": False, "axes.spines.right": False, "lines.linewidth": 2.4,
                     "lines.markersize": 8, "savefig.dpi": 140, "savefig.bbox": "tight"})
NAMES = {"E0": "E0 naive", "E1": "E1 serial opt", "E2": "E2 OMP static", "E3": "E3 OMP sched", "E4": "E4 OMP+simd auto",
         "E5": "E5 AVX2", "E6": "E6 tiled", "E7": "E7 MPI allgather", "E8": "E8 MPI ring", "E9": "E9 hybrid",
         "E10": "E10 BH serial", "E11": "E11 BH OpenMP"}
COL = {"E0": "#7f7f7f", "E1": "#8c564b", "E2": "#1f77b4", "E3": "#17becf", "E4": "#2ca02c", "E5": "#d62728",
       "E6": "#ff7f0e", "E7": "#9467bd", "E8": "#e377c2", "E9": "#bcbd22", "E10": "#393b79", "E11": "#637939"}
ARGS = None
DONE, SKIPPED = [], []


def read(name):
    p = os.path.join(ARGS.results, name)
    if not os.path.exists(p):
        return None
    rows = list(csv.DictReader(open(p)))
    return rows or None


def f(x, d=float("nan")):
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


def per_step(r):
    return f(r["seconds_median"]) / f(r["steps"])


def save(fig, name, src):
    fig.savefig(os.path.join(ARGS.figures, name))
    plt.close(fig)
    DONE.append((name, src))
    print("  wrote", name)


def skip(name, why):
    SKIPPED.append((name, why))
    print("  SKIPPED %s: %s" % (name, why))


def machine():
    d = {}
    p = os.path.join(ARGS.results, "machine_info.txt")
    if os.path.exists(p):
        for line in open(p):
            if "=" in line and not line.startswith("#"):
                k, v = line.strip().split("=", 1); d[k] = v
    return d


def kib(s):
    m = re.match(r"([\d.]+)\s*([KMG])", s or "")
    return float(m.group(1)) * {"K": 1024, "M": 1024 ** 2, "G": 1024 ** 3}[m.group(2)] if m else None


# ---------------------------------------------------------------------------
def plot_ladder():
    rows = read("ladder.csv")
    if not rows:
        return skip("ladder_speedup.png", "results/ladder.csv missing")
    sizes = sorted({int(r["N"]) for r in rows if r["engine"] == "E0"})
    engines = [e for e in NAMES if any(r["engine"] == e for r in rows)]
    fig, axs = plt.subplots(1, 2, figsize=(18, 7))
    w = 0.8 / max(1, len(sizes))
    for k, n in enumerate(sizes):
        xs, ys, gs = [], [], []
        for i, e in enumerate(engines):
            rr = [r for r in rows if r["engine"] == e and int(r["N"]) == n and r["ic"] == "plummer"]
            if rr:
                xs.append(i + k * w); ys.append(f(rr[0]["speedup_vs_E0"])); gs.append(f(rr[0]["gflops"]))
        axs[0].bar(xs, ys, w, label="N=%d" % n)
        axs[1].bar(xs, gs, w, label="N=%d" % n)
        if k == len(sizes) - 1:
            for x, y in zip(xs, ys):
                if not math.isnan(y): axs[0].text(x, y * 1.08, "%.1fx" % y, ha="center", fontsize=10)
    for ax, t, yl in ((axs[0], "Speedup vs E0 (higher = better)", "speedup (log)"), (axs[1], "Achieved GFLOP/s (20 flops/interaction)", "GFLOP/s (log)")):
        ax.set_yscale("log"); ax.set_title(t); ax.set_ylabel(yl)
        ax.set_xticks([i + 0.4 - w / 2 for i in range(len(engines))]); ax.set_xticklabels([NAMES[e] for e in engines], rotation=40, ha="right"); ax.legend()
    axs[0].axhline(1, color="k", lw=1)
    fig.suptitle("The engine ladder (Barnes-Hut GFLOP/s count only the interactions it really computes)")
    save(fig, "ladder_speedup.png", "ladder.csv")


def plot_strong():
    rows = read("strong_scaling.csv")
    if not rows:
        return skip("strong_scaling.png", "results/strong_scaling.csv missing")
    fits = [["engine", "N", "serial_fraction", "max_speedup_1_over_s", "points"]]
    fig, axs = plt.subplots(1, 2, figsize=(18, 7))
    pmax = 1
    for e in sorted({r["engine"] for r in rows}, key=lambda x: int(x[1:])):
        rr = sorted([r for r in rows if r["engine"] == e], key=lambda r: int(r["threads"]))
        t1 = [per_step(r) for r in rr if int(r["threads"]) == 1]
        if not t1:
            continue
        p = np.array([int(r["threads"]) for r in rr], float); S = t1[0] / np.array([per_step(r) for r in rr])
        pmax = max(pmax, p.max())
        axs[0].plot(p, S, "o-", color=COL[e], label="%s (N=%s)" % (NAMES[e], rr[0]["N"]))
        axs[1].plot(p, S / p * 100, "o-", color=COL[e], label=NAMES[e])
        # Amdahl fit S(p) = 1 / (s + (1-s)/p), least squares over s in [0,1]
        grid = np.linspace(0, 1, 10001)
        err = [np.sum((S - 1 / (s + (1 - s) / p)) ** 2) for s in grid]
        s = float(grid[int(np.argmin(err))])
        fits.append([e, rr[0]["N"], "%.4f" % s, "%.1f" % (1 / s if s > 0 else float("inf")), len(p)])
        pp = np.linspace(1, p.max(), 100)
        axs[0].plot(pp, 1 / (s + (1 - s) / pp), "--", color=COL[e], alpha=0.6)
    axs[0].plot([1, pmax], [1, pmax], "k:", label="ideal")
    axs[0].set_xlabel("threads"); axs[0].set_ylabel("speedup vs 1 thread"); axs[0].set_title("Strong scaling (dashed = Amdahl fit)"); axs[0].legend()
    axs[1].axhline(100, color="k", ls=":"); axs[1].set_xlabel("threads"); axs[1].set_ylabel("parallel efficiency (%)"); axs[1].set_title("Parallel efficiency"); axs[1].legend()
    save(fig, "strong_scaling.png", "strong_scaling.csv")
    with open(os.path.join(ARGS.results, "amdahl_fit.csv"), "w", newline="") as fh:
        csv.writer(fh, lineterminator="\n").writerows(fits)


def plot_weak():
    rows = read("weak_scaling.csv")
    if not rows:
        return skip("weak_scaling.png", "results/weak_scaling.csv missing")
    fig, ax = plt.subplots()
    for e in sorted({r["engine"] for r in rows}, key=lambda x: int(x[1:])):
        rr = sorted([r for r in rows if r["engine"] == e], key=lambda r: int(r["threads"]))
        # weak-scaling efficiency: time-per-step at 1 thread / time-per-step at p threads (work per thread fixed)
        # for BH the work grows ~ N log N, so values slightly below 1 are expected even for a perfect machine
        t1 = per_step(rr[0])
        ax.plot([int(r["threads"]) for r in rr], [t1 / per_step(r) for r in rr], "o-", color=COL[e], label="%s  (N from %s to %s)" % (NAMES[e], rr[0]["N"], rr[-1]["N"]))
    ax.axhline(1, color="k", ls=":", label="ideal"); ax.set_ylim(0, 1.2)
    ax.set_xlabel("threads"); ax.set_ylabel("weak-scaling efficiency  T(1)/T(p)"); ax.set_title("Weak scaling (work per thread constant)"); ax.legend()
    save(fig, "weak_scaling.png", "weak_scaling.csv")


def plot_pcore():
    rows = read("pcore_ecore.csv")
    if not rows:
        return skip("pcore_ecore.png", "results/pcore_ecore.csv missing")
    topo = os.path.join(ARGS.results, "pcore_topology.txt")
    groups = None
    if os.path.exists(topo):
        m = re.search(r"groups.*: \[(\d+), (\d+), (\d+)\]", open(topo).read())
        if m: groups = [int(x) for x in m.groups()]
    fig, ax = plt.subplots()
    for tag, label, col in (("order=P-PHT-E", "static schedule", "#d62728"), ("order=P-PHT-E;dynamic", "dynamic,1 schedule", "#1f77b4")):
        rr = sorted([r for r in rows if r["tag"] == tag], key=lambda r: int(r["threads"]))
        if not rr: continue
        t1 = per_step(rr[0])
        ax.plot([int(r["threads"]) for r in rr], [t1 / per_step(r) for r in rr], "o-", color=col, label=label)
    if groups:
        a, b, c = groups
        ax.axvspan(0.5, a + 0.5, color="green", alpha=0.08); ax.axvspan(a + 0.5, a + b + 0.5, color="orange", alpha=0.08); ax.axvspan(a + b + 0.5, a + b + c + 0.5, color="blue", alpha=0.08)
        ymax = ax.get_ylim()[1]
        ax.text(a / 2 + 0.5, ymax * 0.95, "P-cores\n(1 thread each)", ha="center", va="top"); ax.text(a + b / 2 + 0.5, ymax * 0.95, "P-core\nhyper-thread siblings", ha="center", va="top")
        ax.text(a + b + c / 2 + 0.5, ymax * 0.95, "E-cores", ha="center", va="top")
        ax.plot([1, a + b + c], [1, a + b + c], "k:", label="ideal")
    ax.set_xlabel("threads (placed in this order: P-cores, then HT siblings, then E-cores)"); ax.set_ylabel("speedup vs 1 thread")
    ax.set_title("Hybrid CPU: why the scaling curve bends"); ax.legend(loc="lower right")
    save(fig, "pcore_ecore.png", "pcore_ecore.csv")


def plot_sched():
    rows = read("schedule_study.csv")
    if not rows:
        return skip("schedule_study.png", "results/schedule_study.csv missing")
    fig, axs = plt.subplots(1, 2, figsize=(18, 6.5))
    for ax, e, t in zip(axs, ("E3", "E11"), ("E3 brute force (every target costs the same)", "E11 Barnes-Hut (cost depends on local density)")):
        labs = []
        for ic, off in (("uniform", 0), ("collision", 0.4)):
            rr = [r for r in rows if r["engine"] == e and r["ic"] == ic]
            if not rr: continue
            labs = [("%s,%s" % (r["sched"], r["chunk"]) if r["sched"] != "static" else "static") for r in rr]
            ax.bar(np.arange(len(rr)) + off, [per_step(r) * 1000 for r in rr], 0.4, label=ic)
        ax.set_xticks(np.arange(len(labs)) + 0.2); ax.set_xticklabels(labs, rotation=30); ax.set_ylabel("ms per step"); ax.set_title(t); ax.legend()
    save(fig, "schedule_study.png", "schedule_study.csv")


def plot_simd():
    rows, fl = read("simd_study.csv"), read("flag_study.csv")
    if not rows and not fl:
        return skip("simd_study.png", "simd_study.csv / flag_study.csv missing")
    fig, axs = plt.subplots(1, 2, figsize=(18, 6.5))
    if rows:
        rr = [r for r in rows if r["tag"] == "engines_1thread"]
        axs[0].bar([NAMES[r["engine"]] for r in rr], [f(r["gflops"]) for r in rr], color=[COL[r["engine"]] for r in rr])
        for i, r in enumerate(rr): axs[0].text(i, f(r["gflops"]), "%.1f" % f(r["gflops"]), ha="center", va="bottom")
        axs[0].set_ylabel("GFLOP/s, ONE thread"); axs[0].set_title("SIMD study: scalar vs auto-vectorised vs AVX2 intrinsics")
    if fl:
        flags = list(dict.fromkeys(r["tag"] for r in fl)); w = 0.38
        for k, e in enumerate(("E1", "E4")):
            vals = [f(next((r["gflops"] for r in fl if r["engine"] == e and r["tag"] == fg), "nan")) for fg in flags]
            axs[1].bar(np.arange(len(flags)) + k * w, vals, w, label=NAMES[e], color=COL[e])
        axs[1].set_xticks(np.arange(len(flags)) + w / 2); axs[1].set_xticklabels(flags, rotation=25, ha="right"); axs[1].set_ylabel("GFLOP/s, ONE thread"); axs[1].set_title("Compiler flags"); axs[1].legend()
    save(fig, "simd_study.png", "simd_study.csv, flag_study.csv")


def plot_tile():
    rows = read("tile_sweep.csv")
    if not rows:
        return skip("tile_sweep.png", "results/tile_sweep.csv missing")
    m = machine()
    combos = sorted({(int(r["N"]), int(r["threads"])) for r in rows})
    fig, ax = plt.subplots()
    for (n, t) in combos:
        rr = sorted([r for r in rows if r["engine"] == "E6" and int(r["N"]) == n and int(r["threads"]) == t], key=lambda r: int(r["tile"]))
        if not rr: continue
        ax.plot([int(r["tile"]) for r in rr], [f(r["gflops"]) for r in rr], "o-", label="E6 N=%d, %d thr" % (n, t))
        base = [r for r in rows if r["engine"] == "E5" and int(r["N"]) == n and int(r["threads"]) == t]
        if base: ax.axhline(f(base[0]["gflops"]), ls="--", alpha=0.5, color=ax.lines[-1].get_color())
    ax.set_xscale("log", base=2)
    # cache sizes expressed as "particles that fit": 16 bytes per source particle (x,y,z,m floats)
    for key, c in (("cache_L1d", "green"), ("cache_L2", "orange"), ("cache_L3", "purple")):
        b = kib(m.get(key))
        if b:
            x = b / 16
            if 8 <= x <= 20000:
                ax.axvline(x, color=c, ls=":"); ax.text(x, ax.get_ylim()[1], " %s=%s" % (key[6:], m[key]), color=c, rotation=90, va="top")
    ax.set_xlabel("tile size (source particles, 16 bytes each)"); ax.set_ylabel("GFLOP/s"); ax.set_title("Cache tile sweep (dashed = untiled E5 reference)"); ax.legend()
    save(fig, "tile_sweep.png", "tile_sweep.csv, machine_info.txt")


def plot_mpi():
    rows = read("mpi_study.csv")
    if not rows:
        return skip("mpi_study.png", "results/mpi_study.csv missing")
    fig, axs = plt.subplots(1, 2, figsize=(18, 6.5))
    mat = [r for r in rows if r["tag"] == "matrix"]
    # rows were written in the order ring, allgather for every configuration
    ring = mat[0::2]; allg = mat[1::2]
    w = 0.38
    for k, (lab, grp) in enumerate((("ring (overlap)", ring), ("allgather (blocking)", allg))):
        tot = [per_step(r) * 1000 for r in grp]; com = [f(r["comm_seconds"]) / f(r["steps"]) * 1000 for r in grp]
        x = np.arange(len(grp)) + k * w
        axs[0].bar(x, [t - c for t, c in zip(tot, com)], w, label=lab + " compute", color=["#1f77b4", "#ff7f0e"][k])
        axs[0].bar(x, com, w, bottom=[t - c for t, c in zip(tot, com)], label=lab + " comm wait", color=["#aec7e8", "#ffbb78"][k], hatch="//")
    axs[0].set_xticks(np.arange(len(ring)) + w / 2); axs[0].set_xticklabels(["%sx%s" % (r["ranks"], r["threads"]) for r in ring]); axs[0].set_xlabel("ranks x threads (hybrid E9)"); axs[0].set_ylabel("ms per step"); axs[0].set_title("Hybrid matrix: compute vs communication wait"); axs[0].legend(fontsize=10)
    for e, tag, col in (("E7", "blocking", COL["E7"]), ("E8", "ring_overlap", COL["E8"])):
        rr = sorted([r for r in rows if r["tag"] == tag], key=lambda r: int(r["ranks"]))
        axs[1].plot([int(r["ranks"]) for r in rr], [per_step(r) * 1000 for r in rr], "o-", color=col, label=NAMES[e] + " total")
        axs[1].plot([int(r["ranks"]) for r in rr], [f(r["comm_seconds"]) / f(r["steps"]) * 1000 for r in rr], "s--", color=col, alpha=0.6, label=NAMES[e] + " comm wait")
    axs[1].set_xlabel("MPI ranks (1 thread each)"); axs[1].set_ylabel("ms per step"); axs[1].set_title("Blocking vs ring-overlap"); axs[1].legend()
    save(fig, "mpi_study.png", "mpi_study.csv")


def plot_bh():
    rows = read("bh_crossover.csv")
    if rows:
        fig, ax = plt.subplots()
        for e in ("E5", "E10", "E11"):
            rr = sorted([r for r in rows if r["engine"] == e], key=lambda r: int(r["N"]))
            if rr: ax.loglog([int(r["N"]) for r in rr], [per_step(r) for r in rr], "o-", color=COL[e], label=NAMES[e] + (" (brute force)" if e == "E5" else " theta=0.5"))
        ax.set_xlabel("N particles"); ax.set_ylabel("seconds per step"); ax.set_title("Barnes-Hut vs brute force: where is the crossover?"); ax.legend()
        save(fig, "bh_crossover.png", "bh_crossover.csv")
    else:
        skip("bh_crossover.png", "results/bh_crossover.csv missing")
    rows = read("bh_theta.csv")
    if rows:
        rr = sorted([r for r in rows if r["engine"] == "E11"], key=lambda r: f(r["theta"]))
        brute = [r for r in rows if r["engine"] == "E5"]
        fig, axs = plt.subplots(1, 2, figsize=(18, 6.5))
        th = [f(r["theta"]) for r in rr]
        axs[0].semilogy(th, [per_step(r) * 1000 for r in rr], "o-", color=COL["E11"], label="E11 Barnes-Hut")
        if brute: axs[0].axhline(per_step(brute[0]) * 1000, color=COL["E5"], ls="--", label="E5 brute force")
        axs[0].set_xlabel("opening angle theta"); axs[0].set_ylabel("ms per step"); axs[0].set_title("Time vs theta"); axs[0].legend()
        axs[1].semilogy(th, [f(r["force_rms_error_pct"]) for r in rr], "o-", color="#d62728")
        axs[1].set_xlabel("opening angle theta"); axs[1].set_ylabel("RMS force error vs brute force (%)"); axs[1].set_title("Accuracy vs theta")
        save(fig, "bh_accuracy.png", "bh_theta.csv")
    else:
        skip("bh_accuracy.png", "results/bh_theta.csv missing")


# analytic arithmetic intensity (flops per byte if every source is streamed from DRAM per sweep)
def ai_model(engine, iblock=128):
    return {"E0": 20 / 28.0, "E1": 20 / 16.0, "E5": 20 / 2.0, "E6": 20 * iblock / 16.0}.get(engine)


def plot_roofline():
    ce, pts = read("roofline_ceilings.csv"), read("roofline_points.csv")
    if not ce:
        return skip("roofline.png", "results/roofline_ceilings.csv missing")
    peak = {int(r["threads"]): f(r["value"]) for r in ce if r["kind"] == "peak_flops"}
    bw = {int(r["threads"]): f(r["value"]) for r in ce if r["kind"] == "stream_triad"}
    if not peak or not bw:
        return skip("roofline.png", "ceilings incomplete")
    tmax = max(peak); ai = np.logspace(-1.5, 3, 300)
    fig, ax = plt.subplots()
    for t, ls in ((1, "--"), (tmax, "-")):
        if t in peak and t in bw:
            ax.loglog(ai, np.minimum(peak[t], bw[t] * ai), ls, color="k", alpha=0.8 if t == tmax else 0.5, label="roof, %d thread%s (peak %.0f GFLOP/s, %.1f GB/s)" % (t, "s" if t > 1 else "", peak[t], bw[t]))
    if pts:
        for r in pts:
            a = ai_model(r["engine"])
            if a: ax.loglog([a], [f(r["gflops"])], "o", color=COL[r["engine"]], ms=12, label="%s, %s thr: %.1f GFLOP/s" % (NAMES[r["engine"]], r["threads"], f(r["gflops"])))
    ax.set_xlabel("arithmetic intensity (flop/byte, analytic DRAM-streaming model)"); ax.set_ylabel("GFLOP/s"); ax.set_title("Roofline: N-body is compute-bound")
    ax.legend(fontsize=10, loc="lower right")
    save(fig, "roofline.png", "roofline_ceilings.csv, roofline_points.csv")


def plot_perf():
    rows = read("perf_counters.csv")
    if not rows:
        return skip("perf_counters.png", "perf counters not measured (see results/perf_counters.NOTE.txt)")
    fig, axs = plt.subplots(1, 3, figsize=(18, 5.5))
    es = [r["engine"] for r in rows]
    axs[0].bar([NAMES[e] for e in es], [f(r["IPC"]) for r in rows], color=[COL[e] for e in es]); axs[0].set_title("Instructions per cycle")
    axs[1].bar([NAMES[e] for e in es], [f(r["instructions"]) / 1e9 for r in rows], color=[COL[e] for e in es]); axs[1].set_title("Instructions (billions)")
    axs[2].bar([NAMES[e] for e in es], [100 * f(r["cache_misses"]) / max(1, f(r["cache_references"])) for r in rows], color=[COL[e] for e in es]); axs[2].set_title("Cache miss rate (%)")
    for ax in axs: ax.tick_params(axis="x", rotation=30)
    save(fig, "perf_counters.png", "perf_counters.csv")


def plot_precision():
    rows = read("precision_study.csv")
    if not rows:
        return skip("precision_study.png", "results/precision_study.csv missing")
    fig, ax = plt.subplots(figsize=(9, 6))
    for k, p in enumerate(("float", "double")):
        rr = [r for r in rows if r["tag"] == p]
        ax.bar(np.arange(len(rr)) + k * 0.4, [f(r["gflops"]) for r in rr], 0.4, label=p)
        for i, r in enumerate(rr): ax.text(i + k * 0.4, f(r["gflops"]), "%.1f" % f(r["gflops"]), ha="center", va="bottom")
        labels = [NAMES[r["engine"]] for r in rr]
    ax.set_xticks(np.arange(len(labels)) + 0.2); ax.set_xticklabels(labels); ax.set_ylabel("GFLOP/s, one thread"); ax.set_title("float vs double speed"); ax.legend()
    save(fig, "precision_study.png", "precision_study.csv")


def main():
    global ARGS
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default=os.path.join(root, "results"))
    ap.add_argument("--figures", default=os.path.join(root, "docs", "figures"))
    ARGS = ap.parse_args()
    os.makedirs(ARGS.figures, exist_ok=True)
    for fn in (plot_ladder, plot_strong, plot_weak, plot_pcore, plot_sched, plot_simd, plot_tile, plot_mpi, plot_bh, plot_roofline, plot_perf, plot_precision):
        fn()
    print("%d figures written, %d skipped" % (len(DONE), len(SKIPPED)))


if __name__ == "__main__":
    main()
