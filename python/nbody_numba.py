#!/usr/bin/env python3
"""S1 (stretch): the same brute-force N-body in Python + Numba (JIT, parallel).

Why it is here: it shows that the *algorithmic and memory-layout ideas* of the
C++ ladder (SoA arrays, hoisting, parallel loop over targets, SIMD) survive in a
high-level language -- Numba compiles this to LLVM machine code with prange
(threads) and fastmath SIMD. The initial condition uses numpy's RNG, so the
sample is NOT bit-identical to the C++ Plummer sphere (same distribution, same cost).

    python3 python/nbody_numba.py --n 8000 --steps 10 --threads 8
"""
import argparse, time
import numpy as np
import numba as nb


def plummer(n, seed=1):
    rng = np.random.default_rng(seed)
    r = 1.0 / np.sqrt(rng.uniform(1e-10, 1, n) ** (-2 / 3) - 1)
    r = np.minimum(r, 20)
    d = rng.normal(size=(n, 3)); d /= np.linalg.norm(d, axis=1)[:, None]
    pos = d * r[:, None] * (3 * np.pi / 16)
    # velocity by rejection sampling of g(q)=q^2 (1-q^2)^3.5
    q = np.empty(n)
    k = 0
    while k < n:
        x, y = rng.uniform(0, 1, 2 * n), rng.uniform(0, 0.1, 2 * n)
        good = x[y < x * x * (1 - x * x) ** 3.5]
        m = min(len(good), n - k); q[k:k + m] = good[:m]; k += m
    v = q * np.sqrt(2) * (1 + r * r) ** -0.25 * np.sqrt(16 / (3 * np.pi))
    dv = rng.normal(size=(n, 3)); dv /= np.linalg.norm(dv, axis=1)[:, None]
    vel = dv * v[:, None]
    m = np.full(n, 1.0 / n)
    pos -= pos.mean(0); vel -= vel.mean(0)
    return [np.ascontiguousarray(a, dtype=np.float32) for a in (pos[:, 0], pos[:, 1], pos[:, 2], vel[:, 0], vel[:, 1], vel[:, 2], m)]


@nb.njit(parallel=True, fastmath=True, cache=True)
def accel(x, y, z, m, ax, ay, az, eps2):
    n = x.shape[0]
    for i in nb.prange(n):                 # one thread handles a slice of targets
        xi, yi, zi = x[i], y[i], z[i]
        sx = np.float32(0); sy = np.float32(0); sz = np.float32(0)
        for j in range(n):                 # inner loop: fastmath lets LLVM vectorise it
            dx = x[j] - xi; dy = y[j] - yi; dz = z[j] - zi
            r2 = dx * dx + dy * dy + dz * dz + eps2
            inv = np.float32(1.0) / np.sqrt(r2)
            s = m[j] * inv * inv * inv
            sx += dx * s; sy += dy * s; sz += dz * s
        ax[i] = sx; ay[i] = sy; az[i] = sz


@nb.njit(parallel=True, cache=True)
def energy(x, y, z, vx, vy, vz, m, eps2):
    n = x.shape[0]
    ke = 0.0; pe = 0.0
    for i in nb.prange(n):
        ke += 0.5 * m[i] * (vx[i] ** 2 + vy[i] ** 2 + vz[i] ** 2)
        s = 0.0
        for j in range(i + 1, n):
            s += m[j] / np.sqrt((x[j] - x[i]) ** 2 + (y[j] - y[i]) ** 2 + (z[j] - z[i]) ** 2 + eps2)
        pe -= m[i] * s
    return ke + pe


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=4000); ap.add_argument("--steps", type=int, default=10)
    ap.add_argument("--threads", type=int, default=4); ap.add_argument("--dt", type=float, default=0.01)
    ap.add_argument("--eps", type=float, default=0.05)
    a = ap.parse_args()
    nb.set_num_threads(a.threads)
    x, y, z, vx, vy, vz, m = plummer(a.n)
    ax, ay, az = (np.zeros(a.n, np.float32) for _ in range(3))
    eps2 = np.float32(a.eps ** 2); h = np.float32(a.dt / 2); dt = np.float32(a.dt)
    accel(x, y, z, m, ax, ay, az, eps2)           # first call compiles (not timed)
    e0 = energy(x, y, z, vx, vy, vz, m, eps2)
    t0 = time.perf_counter()
    for _ in range(a.steps):
        vx += ax * h; vy += ay * h; vz += az * h
        x += vx * dt; y += vy * dt; z += vz * dt
        accel(x, y, z, m, ax, ay, az, eps2)
        vx += ax * h; vy += ay * h; vz += az * h
    sec = time.perf_counter() - t0
    e1 = energy(x, y, z, vx, vy, vz, m, eps2)
    gf = 20.0 * a.n * a.n * a.steps / sec * 1e-9
    print("numba N=%d steps=%d threads=%d: %.4f s  %.2f GFLOP/s  energy drift %.3g %%" % (a.n, a.steps, a.threads, sec, gf, abs((e1 - e0) / e0) * 100))


if __name__ == "__main__":
    main()
