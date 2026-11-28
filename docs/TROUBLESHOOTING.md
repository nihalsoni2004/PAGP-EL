# TROUBLESHOOTING (WSL2 on Windows 11, i5-1240P)

| symptom | cause / fix |
|---|---|
| `cmake: command not found` / old cmake | `bash scripts/setup_wsl.sh` (needs cmake >= 3.16) |
| `Could NOT find MPI` warning | `sudo apt install libopenmpi-dev openmpi-bin`. Without it E7-E9 report "not built"; everything else works |
| `mpirun: ... not enough slots available` | add `--oversubscribe` (all our scripts and `ctest` do) |
| `mpirun has detected an attempt to run as root` | run as a normal user, or `export OMPI_ALLOW_RUN_AS_ROOT=1 OMPI_ALLOW_RUN_AS_ROOT_CONFIRM=1` |
| `engine 'E5' unknown or not built` | CPU or build has no AVX2: `grep avx2 /proc/cpuinfo`; configure with `-DENABLE_NATIVE=ON` |
| browser cannot open `http://localhost:8000` | WSL2 forwards localhost automatically on Windows 11; try `http://127.0.0.1:8000`; run `scripts/run_demo.sh 8001` if the port is busy; as a last resort `build/nbodyforge_server --host 0.0.0.0` and open the WSL IP (`hostname -I`) |
| page loads but "disconnected" | the server must run in WSL while the page comes from the same host:port; do not open `web/index.html` as a file |
| black panels / no points | WebGL disabled: open `chrome://gpu` or `edge://gpu`; update graphics driver; try another browser |
| UI lags at N > 50 000 | expected: each frame sends N x 16 bytes. Lower N, or untick trails; the physics keeps running at full speed |
| baseline panel says "skipped" | N > 30 000: E0 would take seconds per step. Speedup then says "(estimated)" |
| noisy / unstable benchmark numbers | plug in the laptop, Windows power mode "Best performance", close browsers/IDEs, let it cool; 5 reps + median already help. Thermal throttling makes later runs slower: look at min vs max |
| strange scaling beyond 8 threads | normal on hybrid CPUs: threads 5-8 are hyper-thread siblings and 9-16 are slower E-cores (see `pcore` experiment) |
| OpenMP threads all on one CPU | WSL ignores `OMP_PLACES` if CPUs are limited by `.wslconfig` (`processors=`). Remove the limit, `wsl --shutdown`, restart |
| `perf` not available | expected in WSL2; the project records "NOT MEASURED" and continues (`results/perf_counters.NOTE.txt`) |
| `render_video.py`: ffmpeg not found | `sudo apt install ffmpeg` |
| `bench.py simd` is slow | it compiles 5 flag variants (`build-opt-*`); that is normal (a few minutes once) |
| `numba` import error | stretch only: `pip3 install --user numba` |
| tests: "FAIL ... err=..." on a different CPU/compiler | read the printed numbers; tolerances are documented in ARCHITECTURE.md section 5. Do not loosen them without understanding the cause |
