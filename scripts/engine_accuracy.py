#!/usr/bin/env python3
"""Per-engine accuracy table: every engine vs the naive reference E0 on the same problem.

    python3 scripts/engine_accuracy.py [--n 1000] [--steps 100] [--out results/engine_accuracy.csv]

For each engine: largest position difference to E0 after the run (relative to the
RMS radius of the system), exact total-energy drift and momentum drift.
Accuracy does not depend on the CPU speed, so this is a valid result on any machine.
"""
import argparse, csv, os, re, subprocess, sys
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENG = [("E0", 1), ("E1", 1), ("E2", 1), ("E3", 1), ("E4", 1), ("E5", 1), ("E6", 1), ("E7", 2), ("E8", 2), ("E9", 2), ("E10", 1), ("E11", 1)]


def run(nbf, e, ranks, n, steps, path):
    cmd = [nbf, "--engine", e, "--n", str(n), "--steps", str(steps), "--reps", "1", "--threads", "2", "--theta", "0.5",
           "--energy", "--exact-energy", "--save-final", path]
    if ranks > 1:
        cmd = ["mpirun", "--oversubscribe", "--bind-to", "none", "-np", str(ranks)] + cmd
    env = dict(os.environ, OMPI_ALLOW_RUN_AS_ROOT="1", OMPI_ALLOW_RUN_AS_ROOT_CONFIRM="1")
    r = subprocess.run(cmd, capture_output=True, text=True, env=env)
    if r.returncode:
        sys.exit("failed: %s\n%s" % (" ".join(cmd), r.stderr))
    m = re.search(r"energy drift ([\d.eE+-]+) %\s+momentum drift ([\d.eE+-]+) %", r.stdout)
    return float(m.group(1)), float(m.group(2))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=1000); ap.add_argument("--steps", type=int, default=100)
    ap.add_argument("--nbf", default=os.path.join(ROOT, "build", "nbf"))
    ap.add_argument("--out", default=os.path.join(ROOT, "results", "engine_accuracy.csv"))
    a = ap.parse_args()
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    tmp, res, ref = "/tmp/nbf_acc_%d.bin", {}, None
    for e, r in ENG:
        res[e] = run(a.nbf, e, r, a.n, a.steps, tmp % 0)
        pos = np.fromfile(tmp % 0, dtype=np.float64).reshape(-1, 3)
        if e == "E0":
            ref = pos.copy(); rms = float(np.sqrt(np.mean(np.sum(ref ** 2, axis=1))))
        err = float(np.max(np.abs(pos - ref)) / rms)
        res[e] = (err,) + res[e]
        print("%-4s position error vs E0 %.2e   energy drift %.3g %%   momentum drift %.3g %%" % ((e,) + res[e]))
    os.remove(tmp % 0)
    with open(a.out, "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["engine", "N", "steps", "max_pos_error_rel_rms", "energy_drift_pct", "momentum_drift_pct"])
        for e, _ in ENG:
            w.writerow([e, a.n, a.steps, "%.4e" % res[e][0], "%.4g" % res[e][1], "%.4g" % res[e][2]])
    print("wrote", a.out)


if __name__ == "__main__":
    main()
