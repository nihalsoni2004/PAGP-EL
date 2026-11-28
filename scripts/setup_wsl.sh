#!/usr/bin/env bash
# One-time setup for Ubuntu on WSL2 (also works on a plain Ubuntu/Debian machine).
set -e
echo "Installing build tools, OpenMPI, Python plotting libs, ffmpeg, perf ..."
sudo apt-get update
sudo apt-get install -y build-essential cmake git libopenmpi-dev openmpi-bin \
    python3 python3-pip python3-matplotlib python3-numpy ffmpeg linux-tools-generic || true
# linux-tools / perf rarely works inside WSL2; the project handles its absence
pip3 install --user numba 2>/dev/null || pip3 install --user --break-system-packages numba || echo "numba optional (stretch S1/S2)"
echo
echo "Checking toolchain:"
g++ --version | head -1; cmake --version | head -1; mpirun --version | head -1
if grep -q avx2 /proc/cpuinfo; then echo "AVX2: yes"; else echo "AVX2: NO -> engines E5/E6 will not be built"; fi
echo "Logical CPUs: $(nproc)"
echo "Done. Next:  make build && make test"
