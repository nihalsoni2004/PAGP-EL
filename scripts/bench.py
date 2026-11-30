#!/usr/bin/env python3
"""NBodyForge benchmark driver.

Runs the experiments of the project spec (section 5) by calling the `nbf`
binary, and writes machine-readable CSV files into results/.

    python3 scripts/bench.py machine            # CPU info, caches, toolchain
    python3 scripts/bench.py ladder strong      # some experiments
    python3 scripts/bench.py all                # everything
    python3 scripts/bench.py all --quick --out /tmp/quick   # tiny smoke test

Fair-measurement rules applied: 1 warm-up run discarded (inside nbf), 5
repetitions (median/min/max reported), OMP_PROC_BIND + OMP_PLACES always set,
CPU model recorded in machine_info.txt.  NOTHING here invents numbers: every
row comes from a real run. If an experiment cannot run, a note is written.
"""
import argparse, csv, datetime, glob, os, platform, re, shutil, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NPROC = os.cpu_count() or 1
EXPERIMENTS = ["machine", "ladder", "strong", "weak", "pcore", "sched", "simd", "tile",
               "mpi", "bh", "roofline", "perf", "precision"]


class Ctx:
    def __init__(self, a):
        self.quick = a.quick
        self.out = os.path.abspath(a.out)
        self.build = os.path.abspath(a.build)
        self.build_double = os.path.abspath(a.build_double)
        self.reps = 2 if a.quick else a.reps
        self.maxthreads = a.max_threads or (min(NPROC, 4) if a.quick else 16)
        os.makedirs(self.out, exist_ok=True)
        self.nbf = os.path.join(self.build, "nbf")
        self.places = None  # set by topology()

    def n(self, full):  # shrink problem sizes in quick mode
        return max(200, full // 20) if self.quick else full

    def threads(self, lst):
        lst = [t for t in lst if t <= self.maxthreads]
        return lst or [1]


# ----------------------------------------------------------------------------
def sh(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def topology():
    """Return logical CPUs ordered P-core first thread, P-core HT siblings, E-cores.
    Falls back to 0..N-1 if lscpu cannot be parsed."""
    r = sh(["lscpu", "-e=CPU,CORE,MAXMHZ"])
    rows = []
    for line in r.stdout.splitlines()[1:]:
        f = line.split()
        if len(f) >= 2:
            try:
                rows.append((int(f[0]), int(f[1]), float(f[2]) if len(f) > 2 and f[2] not in ("-", "") else 0.0))
            except ValueError:
                pass
    if not rows:
        return list(range(NPROC)), []
    cores = {}
    for cpu, core, mhz in rows:
        cores.setdefault(core, []).append(cpu)
    pcores = sorted([c for c in cores.values() if len(c) > 1])
    ecores = sorted([c for c in cores.values() if len(c) == 1])
    if not pcores:                        # non-hybrid, no SMT
        return sorted(sum(ecores, [])), []
    order = [c[0] for c in pcores] + [c[1] for c in pcores] + sum(ecores, [])
    return order, [len(pcores), len(pcores), len(ecores)]


def env_for(ctx, order=None, bind="close"):
    e = dict(os.environ)
    e["OMP_PROC_BIND"] = bind
    e["OMP_PLACES"] = order if order else "cores"
    e.setdefault("OMPI_ALLOW_RUN_AS_ROOT", "1")
    e.setdefault("OMPI_ALLOW_RUN_AS_ROOT_CONFIRM", "1")
    return e


def run(ctx, csvname, engine, n, steps, threads=1, ranks=1, extra=(), env=None, binary=None, tag=""):
    """One nbf invocation appending a row to results/<csvname>."""
    path = os.path.join(ctx.out, csvname)
    cmd = [binary or ctx.nbf, "--engine", engine, "--n", str(n), "--steps", str(steps),
           "--threads", str(threads), "--reps", str(ctx.reps), "--csv", path, "--tag", tag] + [str(x) for x in extra]
    if ranks > 1:
        cmd = ["mpirun", "--oversubscribe", "--bind-to", "none", "-np", str(ranks)] + cmd
        env = dict(env or env_for(ctx)); env["OMP_PROC_BIND"] = "false"; env.pop("OMP_PLACES", None)
    r = sh(cmd, env=env or env_for(ctx, ctx.places))
    if r.returncode != 0:
        print("  FAILED:", " ".join(cmd), "\n", r.stdout[-300:], r.stderr[-300:])
        return None
    print("  ", engine, "N=%d" % n, "thr=%d" % threads, "ranks=%d" % ranks, r.stdout.splitlines()[2].strip() if len(r.stdout.splitlines()) > 2 else "")
    return r.stdout


QUICK = False


def steps_for(n, base=2e9):
    """Steps so that a run is about `base` brute-force interactions (1..200 steps)."""
    if QUICK:
        base = base / 100
    return max(1, min(200, int(base / (n * n))))


# ----------------------------------------------------------------------------
def exp_machine(ctx):
    L = []
    L.append("# NBodyForge machine_info (written %s)" % datetime.datetime.now().isoformat(timespec="seconds"))
    lscpu = sh(["lscpu"]).stdout
    L.append("platform=%s" % platform.platform())
    for key in ("Model name", "CPU(s)", "Thread(s) per core", "Core(s) per socket", "Flags"):
        m = re.search(r"^%s:\s*(.*)$" % re.escape(key), lscpu, re.M)
        if m:
            v = m.group(1)
            if key == "Flags":
                v = " ".join(f for f in ("avx", "avx2", "fma", "avx512f") if re.search(r"\b%s\b" % f, v)) or "none of avx/avx2/fma/avx512f"
                key = "SIMD flags present"
            L.append("%s=%s" % (key, v))
    for idx in sorted(glob.glob("/sys/devices/system/cpu/cpu0/cache/index*")):
        try:
            lvl = open(idx + "/level").read().strip(); typ = open(idx + "/type").read().strip()
            size = open(idx + "/size").read().strip()
            if typ != "Instruction":
                L.append("cache_L%s%s=%s" % (lvl, "d" if typ == "Data" else "", size))
        except OSError:
            pass
    L.append("nproc=%d" % NPROC)
    for cmd in (["g++", "--version"], ["cmake", "--version"], ["mpirun", "--version"]):
        try:
            L.append("%s=%s" % (cmd[0], sh(cmd).stdout.splitlines()[0]))
        except Exception:
            L.append("%s=not found" % cmd[0])
    gov = "/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor"
    L.append("cpu_governor=%s" % (open(gov).read().strip() if os.path.exists(gov) else "not visible inside WSL"))
    L.append("power_mode=NOT MEASURED (Windows power mode is not visible from WSL: write it here by hand, e.g. 'plugged in, Best performance')")
    L.append("git_commit=%s" % sh(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT).stdout.strip())
    L.append("")
    L.append("## lscpu -e (shows which logical CPUs are P-cores / E-cores via MAXMHZ)")
    L.append(sh(["lscpu", "-e"]).stdout)
    open(os.path.join(ctx.out, "machine_info.txt"), "w").write("\n".join(L))
    open(os.path.join(ctx.out, "lscpu_e.txt"), "w").write(sh(["lscpu", "-e"]).stdout)
    print("wrote machine_info.txt")


def exp_ladder(ctx):
    csvn = "ladder.csv"
    T = ctx.maxthreads
    sizes = [ctx.n(2000), ctx.n(8000), ctx.n(20000)]
    for n in sizes:
        st = steps_for(n, 1.5e9)
        for e in ["E0", "E1"]:
            run(ctx, csvn, e, n, st, 1)
        for e in ["E2", "E3", "E4", "E5", "E6"]:
            run(ctx, csvn, e, n, st, T)
        for e in ["E10", "E11"]:
            run(ctx, csvn, e, n, max(1, st), 1 if e == "E10" else T, extra=["--theta", 0.5])
        if shutil.which("mpirun"):
            r = max(1, min(4, T))
            run(ctx, csvn, "E7", n, st, 1, ranks=r)
            run(ctx, csvn, "E8", n, st, 1, ranks=r)
            run(ctx, csvn, "E9", n, st, max(1, T // r), ranks=r)
    # bigger problems: only the algorithms that can still finish (E0 would take minutes per step)
    for n in [ctx.n(50000), ctx.n(100000), ctx.n(200000)]:
        run(ctx, csvn, "E10", n, 2, 1, extra=["--theta", 0.5])
        run(ctx, csvn, "E11", n, 2, T, extra=["--theta", 0.5])


def exp_quickladder(ctx):
    """About 2 minutes: all 12 engines at the demo's problem size (N=13000, 8 threads). Prints a table to paste into the slides."""
    path = os.path.join(ctx.out, "quick_ladder.csv")
    if os.path.exists(path):
        os.remove(path)
    n, st, T = ctx.n(13000), 2, min(8, ctx.maxthreads)
    plan = [("E0", 1, 1), ("E1", 1, 1), ("E2", T, 1), ("E3", T, 1), ("E4", T, 1), ("E5", T, 1), ("E6", T, 1),
            ("E7", 1, 4), ("E8", 1, 4), ("E9", max(1, T // 2), 2), ("E10", 1, 1), ("E11", T, 1)]
    for e, t, r in plan:
        if r > 1 and not shutil.which("mpirun"):
            print("  skipping", e, "(mpirun not found)")
            continue
        run(ctx, "quick_ladder.csv", e, n, st, t, ranks=r, extra=["--theta", 0.5], tag="quick_ladder")
    rows = list(csv.DictReader(open(path)))
    base = next((float(x["seconds_median"]) / int(x["steps"]) for x in rows if x["engine"] == "E0"), None)
    print("\nQUICK LADDER  N=%d  (copy this table)\n%-5s %-14s %10s %10s %14s" % (n, "id", "threads x ranks", "ms/step", "GFLOP/s", "speedup vs E0"))
    for x in rows:
        per = float(x["seconds_median"]) / int(x["steps"])
        print("%-5s %-14s %10.2f %10.2f %13.1fx" % (x["engine"], "%sx%s" % (x["threads"], x["ranks"]), per * 1000, float(x["gflops"]), base / per if base else float("nan")))


def exp_strong(ctx):
    for eng, n, st in [("E2", ctx.n(8000), 2), ("E5", ctx.n(20000), 3), ("E11", ctx.n(100000), 2)]:
        for t in ctx.threads([1, 2, 4, 6, 8, 12, 16]):
            run(ctx, "strong_scaling.csv", eng, n, st, t, extra=["--theta", 0.5])


def exp_weak(ctx):
    base = ctx.n(5000)
    for t in ctx.threads([1, 2, 4, 8, 16]):
        # brute force work ~ N^2  ->  N = base * sqrt(t) keeps work per thread constant
        run(ctx, "weak_scaling.csv", "E5", int(base * t ** 0.5), 3, t, tag="work_per_thread_const")
    base = ctx.n(20000)
    for t in ctx.threads([1, 2, 4, 8, 16]):
        run(ctx, "weak_scaling.csv", "E11", base * t, 2, t, extra=["--theta", 0.5], tag="particles_per_thread_const")


def exp_pcore(ctx):
    order, groups = topology()
    places = ",".join("{%d}" % c for c in order)
    open(os.path.join(ctx.out, "pcore_topology.txt"), "w").write(
        "thread placement order (logical CPUs): %s\ngroups (P cores, P hyper-thread siblings, E cores): %s\n" % (order, groups))
    env = env_for(ctx, places, "close")
    n = ctx.n(20000)
    for t in ctx.threads(list(range(1, len(order) + 1))):
        run(ctx, "pcore_ecore.csv", "E5", n, 3, t, env=env, tag="order=P-PHT-E")
    for t in ctx.threads(list(range(1, len(order) + 1))):  # dynamic schedule copes better with unequal cores
        run(ctx, "pcore_ecore.csv", "E5", n, 3, t, env=env, extra=["--sched", "dynamic", "--chunk", 1], tag="order=P-PHT-E;dynamic")


def exp_sched(ctx):
    T = ctx.maxthreads
    variants = [("static", 0)] + [("dynamic", c) for c in (1, 16, 64, 256)] + [("guided", 16)]
    for ic in ("uniform", "collision"):
        for sched, chunk in variants:
            run(ctx, "schedule_study.csv", "E3", ctx.n(10000), 3, T, extra=["--ic", ic, "--sched", sched, "--chunk", chunk])
            run(ctx, "schedule_study.csv", "E11", ctx.n(60000), 2, T, extra=["--ic", ic, "--sched", sched, "--chunk", chunk, "--theta", 0.5])


def build_variant(ctx, name, flags, native):
    d = os.path.join(ROOT, "build-opt-" + name)
    cm = ["cmake", "-S", ROOT, "-B", d, "-DENABLE_MPI=OFF", "-DBUILD_TESTS=OFF", "-DNBF_OPT_FLAGS=" + flags,
          "-DENABLE_NATIVE=" + ("ON" if native else "OFF"), "-DCMAKE_BUILD_TYPE=Release"]
    if sh(cm).returncode != 0 or sh(["cmake", "--build", d, "-j", str(NPROC), "--target", "nbf"]).returncode != 0:
        print("  build failed for variant", name)
        return None
    return os.path.join(d, "nbf")


def exp_simd(ctx):
    n = ctx.n(4000); st = steps_for(n, 1e9)
    # (a) the same machine, one thread: scalar vs auto-vectorised vs hand AVX2
    for e in ["E0", "E1", "E4", "E5"]:
        run(ctx, "simd_study.csv", e, n, st, 1, tag="engines_1thread")
    # (b) compiler flag study on the serial engines
    variants = [("O0", "-O0", False), ("O2", "-O2", False), ("O3", "-O3", False),
                ("O3-native", "-O3", True), ("O3-native-fastmath", "-O3 -ffast-math", True)]
    for name, flags, native in variants:
        b = build_variant(ctx, name, flags, native)
        if not b:
            continue
        label = (flags + (" -march=native" if native else "")).strip()
        for e in ["E1", "E4"]:
            run(ctx, "flag_study.csv", e, n, st, 1, binary=b, tag=label)


def exp_tile(ctx):
    for n in [ctx.n(20000), ctx.n(60000)]:
        for t in ctx.threads([1, 16]):
            run(ctx, "tile_sweep.csv", "E5", n, 1, t, tag="untiled_reference")
            for tile in [16, 32, 64, 128, 256, 512, 1024, 2048, 4096, 8192]:
                run(ctx, "tile_sweep.csv", "E6", n, 1, t, extra=["--tile", tile, "--iblock", 128])


def exp_mpi(ctx):
    if not shutil.which("mpirun"):
        open(os.path.join(ctx.out, "mpi_study.NOTE.txt"), "w").write("mpirun not found: MPI study not measured\n"); return
    T = ctx.maxthreads
    n = ctx.n(20000)
    for r, t in [(1, 16), (2, 8), (4, 4), (8, 2), (16, 1)]:
        if r * t > max(T, 1) * (1 if not ctx.quick else 4):
            continue
        for comm in ("ring", "allgather"):
            run(ctx, "mpi_study.csv", "E9", n, 2, t, ranks=r, extra=["--comm", comm], tag="matrix")
    for r in [r for r in (1, 2, 4, 8) if r <= max(T, 2)]:
        run(ctx, "mpi_study.csv", "E7", n, 2, 1, ranks=r, tag="blocking")
        run(ctx, "mpi_study.csv", "E8", n, 2, 1, ranks=r, tag="ring_overlap")


def exp_bh(ctx):
    T = ctx.maxthreads
    for n in [1000, 2000, 5000, 10000, 20000, 50000, 100000, 200000]:
        n = ctx.n(n) if ctx.quick else n
        st = 2
        if n <= 100000:
            run(ctx, "bh_crossover.csv", "E5", n, st, T)
        run(ctx, "bh_crossover.csv", "E10", n, st, 1, extra=["--theta", 0.5])
        run(ctx, "bh_crossover.csv", "E11", n, st, T, extra=["--theta", 0.5])
    n = ctx.n(20000)
    for th in [0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 1.0, 1.2]:
        run(ctx, "bh_theta.csv", "E11", n, 2, T, extra=["--theta", th, "--force-error"])
    run(ctx, "bh_theta.csv", "E5", n, 2, T, tag="brute_force_reference")


def exp_roofline(ctx):
    rows = [["kind", "threads", "value", "unit"]]
    for t in sorted({1, ctx.maxthreads}):
        for exe, kind, unit in (("bench_peak", "peak_flops", "GFLOP/s"), ("bench_stream", "stream_triad", "GB/s")):
            r = sh([os.path.join(ctx.build, exe), str(t)], env=env_for(ctx, ctx.places))
            parts = r.stdout.strip().split(",")
            if len(parts) == 3:
                rows.append([kind, parts[1], parts[2], unit]); print("  ", r.stdout.strip())
    with open(os.path.join(ctx.out, "roofline_ceilings.csv"), "w", newline="") as f:
        csv.writer(f, lineterminator="\n").writerows(rows)
    n = ctx.n(20000)  # engine points: measured with the same harness
    for e, t in [("E0", 1), ("E1", 1), ("E5", 1), ("E6", 1), ("E5", ctx.maxthreads), ("E6", ctx.maxthreads)]:
        run(ctx, "roofline_points.csv", e, n, steps_for(n, 1e9), t, extra=["--iblock", 128, "--tile", 2048])


def exp_perf(ctx):
    note = os.path.join(ctx.out, "perf_counters.NOTE.txt")
    if not shutil.which("perf"):
        open(note, "w").write("perf not installed: hardware counters NOT MEASURED (timing-based analysis only).\n"); print("  perf missing"); return
    events = "instructions,cycles,cache-misses,cache-references,branch-misses,branches"
    n = ctx.n(8000)
    rows = [["engine", "N", "instructions", "cycles", "IPC", "cache_misses", "cache_references", "branch_misses", "branches"]]
    for e, extra in [("E0", []), ("E1", []), ("E5", []), ("E6", ["--tile", 1024])]:
        cmd = ["perf", "stat", "-x,", "-e", events, ctx.nbf, "--engine", e, "--n", str(n), "--steps", "1", "--reps", "1", "--threads", "1"] + extra
        r = sh(cmd, env=env_for(ctx, ctx.places))
        vals = {}
        for line in r.stderr.splitlines():
            f = line.split(",")
            if len(f) > 2 and f[0].replace(".", "").isdigit():
                vals[f[2].split(":")[0]] = float(f[0])
        if "instructions" not in vals:
            open(note, "w").write("perf is installed but counters are unavailable (typical in WSL2). NOT MEASURED.\n" + r.stderr[:500]); print("  perf counters unavailable"); return
        rows.append([e, n, vals["instructions"], vals["cycles"], vals["instructions"] / max(vals["cycles"], 1), vals.get("cache-misses", ""),
                     vals.get("cache-references", ""), vals.get("branch-misses", ""), vals.get("branches", "")])
    with open(os.path.join(ctx.out, "perf_counters.csv"), "w", newline="") as f:
        csv.writer(f, lineterminator="\n").writerows(rows)


def exp_precision(ctx):
    if not os.path.exists(os.path.join(ctx.build_double, "nbf")):
        open(os.path.join(ctx.out, "precision_study.NOTE.txt"), "w").write("double build missing (make build-double): NOT MEASURED\n"); return
    n = ctx.n(4000); st = steps_for(n, 1e9)
    for label, b in (("float", ctx.nbf), ("double", os.path.join(ctx.build_double, "nbf"))):
        for e in ["E1", "E5"]:
            run(ctx, "precision_study.csv", e, n, st, 1, binary=b, extra=["--energy"], tag=label)
    # trajectory error: same short run in float and double, compare final positions
    import struct
    ne, se = 1000, 100
    paths = {}
    for label, b in (("float", ctx.nbf), ("double", os.path.join(ctx.build_double, "nbf"))):
        p = os.path.join(ctx.out, "final_%s.bin" % label); paths[label] = p
        sh([b, "--engine", "E1", "--n", str(ne), "--steps", str(se), "--reps", "1", "--save-final", p])
    try:
        import numpy as np
        a, d = (np.fromfile(paths[k], dtype=np.float64) for k in ("float", "double"))
        rms = float(np.sqrt(np.mean(d ** 2)))
        err = float(np.max(np.abs(a - d)) / rms)
        with open(os.path.join(ctx.out, "precision_error.csv"), "w", newline="") as f:
            w = csv.writer(f, lineterminator="\n"); w.writerow(["N", "steps", "engine", "max_pos_error_float_vs_double_rel_rms"]); w.writerow([ne, se, "E1", "%.6e" % err])
        for p in paths.values(): os.remove(p)
    except Exception as ex:
        print("  precision error step failed:", ex)


# ----------------------------------------------------------------------------
def postprocess(ctx):
    """Fill speedup_vs_E0, efficiency and git_commit columns of every results CSV."""
    commit = sh(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT).stdout.strip() or "unknown"
    ref = {}  # (N, ic) -> seconds per step of E0
    lad = os.path.join(ctx.out, "ladder.csv")
    simd = os.path.join(ctx.out, "simd_study.csv")
    for p in (lad, simd):
        if os.path.exists(p):
            for r in csv.DictReader(open(p)):
                if r["engine"] == "E0" and int(r["threads"]) == 1:
                    ref[(int(r["N"]), r["ic"])] = float(r["seconds_median"]) / int(r["steps"])
    for p in glob.glob(os.path.join(ctx.out, "*.csv")):
        rows = list(csv.DictReader(open(p)))
        if not rows or "speedup_vs_E0" not in rows[0]:
            continue
        base = {}  # same engine, N, ic, sched, tag family at one thread/rank -> per-step time
        for r in rows:
            if int(r["threads"]) * int(r["ranks"]) == 1:
                base[(r["engine"], r["N"], r["ic"], r["sched"], r["chunk"], r["tile"], r["tag"].split(";")[0], r["precision"])] = float(r["seconds_median"]) / int(r["steps"])
        for r in rows:
            per = float(r["seconds_median"]) / int(r["steps"])
            e0 = ref.get((int(r["N"]), r["ic"]))
            r["speedup_vs_E0"] = "%.4f" % (e0 / per) if e0 and r["precision"] == "float" else ""
            b = base.get((r["engine"], r["N"], r["ic"], r["sched"], r["chunk"], r["tile"], r["tag"].split(";")[0], r["precision"]))
            r["efficiency"] = "%.4f" % (b / per / (int(r["threads"]) * int(r["ranks"]))) if b else ""
            if r["git_commit"] in ("unknown", ""):
                r["git_commit"] = commit
        with open(p, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()), lineterminator="\n"); w.writeheader(); w.writerows(rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("experiments", nargs="+", help="machine ladder strong weak pcore sched simd tile mpi bh roofline perf precision | all")
    ap.add_argument("--out", default=os.path.join(ROOT, "results"))
    ap.add_argument("--build", default=os.path.join(ROOT, "build"))
    ap.add_argument("--build-double", default=os.path.join(ROOT, "build-double"))
    ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--quick", action="store_true", help="tiny sizes, 2 reps: only to test the pipeline")
    ap.add_argument("--max-threads", type=int, default=0)
    a = ap.parse_args()
    ctx = Ctx(a)
    global QUICK
    QUICK = a.quick
    if not os.path.exists(ctx.nbf):
        sys.exit("build first:  make build")
    order, _ = topology()
    ctx.places = None
    exps = EXPERIMENTS if "all" in a.experiments else a.experiments
    for e in exps:
        print("=== experiment:", e)
        globals()["exp_" + e](ctx)
    postprocess(ctx)
    print("done ->", ctx.out)


if __name__ == "__main__":
    main()
