#!/usr/bin/env python3
"""Render a galaxy-collision video (MP4) from a real simulation run.

    python3 scripts/render_video.py --n 20000 --frames 900 --out docs/demo/collision.mp4

Pipeline: `nbf --dump` runs the chosen engine and stores positions every
`--every` steps -> this script draws a glowing density image per frame with
NumPy/Matplotlib colormaps -> frames are piped to ffmpeg (H.264).
No placeholder data: if ffmpeg or the nbf binary is missing it stops with a message.
"""
import argparse, os, shutil, subprocess, sys, tempfile
import numpy as np
from matplotlib import colormaps

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=20000); ap.add_argument("--frames", type=int, default=900)
    ap.add_argument("--every", type=int, default=3, help="simulation steps between frames")
    ap.add_argument("--engine", default="E5"); ap.add_argument("--threads", type=int, default=os.cpu_count() or 1)
    ap.add_argument("--ic", default="collision"); ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--width", type=int, default=1280); ap.add_argument("--height", type=int, default=720)
    ap.add_argument("--out", default=os.path.join(ROOT, "docs", "demo", "collision.mp4"))
    ap.add_argument("--nbf", default=os.path.join(ROOT, "build", "nbf"))
    ap.add_argument("--dt", type=float, default=0.01)
    a = ap.parse_args()
    if not shutil.which("ffmpeg"): sys.exit("ffmpeg not found (sudo apt install ffmpeg)")
    if not os.path.exists(a.nbf): sys.exit("nbf binary not found: run `make build` first")
    os.makedirs(os.path.dirname(a.out), exist_ok=True)

    steps = (a.frames - 1) * a.every
    tmp = tempfile.mktemp(suffix=".bin")
    print("simulating %d steps of N=%d with %s ..." % (steps, a.n, a.engine))
    r = subprocess.run([a.nbf, "--engine", a.engine, "--n", str(a.n), "--ic", a.ic, "--steps", str(steps), "--dump", tmp,
                        "--dump-every", str(a.every), "--threads", str(a.threads), "--dt", str(a.dt), "--theta", "0.5"], capture_output=True, text=True)
    if r.returncode: sys.exit(r.stderr)
    raw = np.fromfile(tmp, dtype=np.float32); os.remove(tmp)
    n = int(raw[:1].view(np.int32)[0]); frames = raw[1:].reshape(-1, n, 3)
    print("got %d frames of %d particles; encoding ..." % (len(frames), n))

    # fixed camera: tilt the scene and keep the view window constant for all frames
    tilt = np.deg2rad(55.0); c, s = np.cos(tilt), np.sin(tilt)
    def project(p):
        return p[:, 0], c * p[:, 1] - s * p[:, 2]
    sample = frames[:: max(1, len(frames) // 40)].reshape(-1, 3)
    sx, sy = project(sample)
    half_w = np.percentile(np.abs(sx), 99.7) * 1.15
    half_h = max(np.percentile(np.abs(sy), 99.7) * 1.3, half_w * a.height / a.width)
    half_w = max(half_w, half_h * a.width / a.height)
    cmap = colormaps["inferno"]
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (a.width, a.height),
                           "-r", str(a.fps), "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", a.out], stdin=subprocess.PIPE)
    glow = np.zeros((a.height, a.width), np.float32)
    for k, p in enumerate(frames):
        x, y = project(p)
        ix = ((x + half_w) / (2 * half_w) * a.width).astype(int); iy = ((half_h - y) / (2 * half_h) * a.height).astype(int)
        ok = (ix >= 0) & (ix < a.width) & (iy >= 0) & (iy < a.height)
        img = np.bincount(iy[ok] * a.width + ix[ok], minlength=a.width * a.height).reshape(a.height, a.width).astype(np.float32)
        # cheap glow: sum of a few shifted/blurred copies
        for sh in (1, 2, 4):
            img = img + 0.5 / sh * (np.roll(img, sh, 0) + np.roll(img, -sh, 0) + np.roll(img, sh, 1) + np.roll(img, -sh, 1)) * 0.25
        glow = 0.80 * glow + img        # short trails
        v = np.log1p(glow * (4000.0 / max(1, n)))
        v = np.clip(v / 3.0, 0, 1)
        ff.stdin.write((cmap(v)[:, :, :3] * 255).astype(np.uint8).tobytes())
        if k % 100 == 0: print("  frame", k)
    ff.stdin.close(); ff.wait()
    print("wrote", a.out)


if __name__ == "__main__":
    main()
