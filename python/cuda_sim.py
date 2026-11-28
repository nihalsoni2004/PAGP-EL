#!/usr/bin/env python3
"""S2 (stretch): the classic GPU N-body kernel, run in the Numba CUDA *simulator*.

There is NO GPU in this project's lab machine, so this file is an honest
simulation: NUMBA_ENABLE_CUDASIM=1 executes every GPU thread as ordinary Python,
which is far too slow for speed measurements (and none are claimed). Its value is
educational and verifiable: the kernel below is exactly what would run on a GPU
and it is checked against a NumPy reference.

CPU idea  ->  GPU idea
  parallel for over targets i      one CUDA thread per target i
  cache tile of sources            __shared__ memory tile loaded cooperatively
  (implicit) loop barrier          cuda.syncthreads()
  OpenMP threads (16)              blocks x threads (thousands, scheduled by hardware)

    python3 python/cuda_sim.py            # N=192, checks against NumPy
On a machine with an NVIDIA GPU remove the environment line below and use larger N.
"""
import os
os.environ.setdefault("NUMBA_ENABLE_CUDASIM", "1")   # simulator: no GPU needed
import math
import numpy as np
from numba import cuda, float32

TILE = 32  # threads per block == particles per shared-memory tile


@cuda.jit
def accel_kernel(x, y, z, m, ax, ay, az, eps2, n):
    sx = cuda.shared.array(TILE, dtype=float32)    # shared memory tile of source positions/masses
    sy = cuda.shared.array(TILE, dtype=float32)
    sz = cuda.shared.array(TILE, dtype=float32)
    sm = cuda.shared.array(TILE, dtype=float32)
    i = cuda.blockIdx.x * cuda.blockDim.x + cuda.threadIdx.x
    t = cuda.threadIdx.x
    xi = yi = zi = float32(0)
    if i < n:
        xi, yi, zi = x[i], y[i], z[i]
    axi = ayi = azi = float32(0)
    for tile in range((n + TILE - 1) // TILE):
        j = tile * TILE + t
        if j < n:                                  # every thread loads ONE source into the tile
            sx[t], sy[t], sz[t], sm[t] = x[j], y[j], z[j], m[j]
        else:
            sx[t] = sy[t] = sz[t] = float32(0); sm[t] = float32(0)
        cuda.syncthreads()                         # wait until the whole tile is loaded
        for k in range(TILE):                      # all threads now reuse the tile from fast memory
            dx = sx[k] - xi; dy = sy[k] - yi; dz = sz[k] - zi
            r2 = dx * dx + dy * dy + dz * dz + eps2
            inv = float32(1.0) / math.sqrt(r2)
            s = sm[k] * inv * inv * inv
            axi += dx * s; ayi += dy * s; azi += dz * s
        cuda.syncthreads()                         # do not overwrite the tile before everyone is done
    if i < n:
        ax[i] = axi; ay[i] = ayi; az[i] = azi


def numpy_reference(x, y, z, m, eps2):
    dx = x[None, :] - x[:, None]; dy = y[None, :] - y[:, None]; dz = z[None, :] - z[:, None]
    inv3 = (dx * dx + dy * dy + dz * dz + eps2) ** -1.5
    return (dx * inv3 * m[None, :]).sum(1), (dy * inv3 * m[None, :]).sum(1), (dz * inv3 * m[None, :]).sum(1)


def main(n=192):
    rng = np.random.default_rng(3)
    x, y, z = (rng.normal(size=n).astype(np.float32) for _ in range(3))
    m = np.full(n, 1.0 / n, np.float32)
    ax, ay, az = (np.zeros(n, np.float32) for _ in range(3))
    blocks = (n + TILE - 1) // TILE
    accel_kernel[blocks, TILE](x, y, z, m, ax, ay, az, np.float32(0.05 ** 2), n)
    rx, ry, rz = numpy_reference(x.astype(np.float64), y.astype(np.float64), z.astype(np.float64), m.astype(np.float64), 0.05 ** 2)
    err = max(np.max(np.abs(ax - rx)), np.max(np.abs(ay - ry)), np.max(np.abs(az - rz))) / np.max(np.abs(rx))
    print("simulated CUDA kernel, N=%d, %d blocks x %d threads: max relative error vs NumPy = %.2e  -> %s"
          % (n, blocks, TILE, err, "PASS" if err < 1e-4 else "FAIL"))
    return 0 if err < 1e-4 else 1


if __name__ == "__main__":
    raise SystemExit(main())
