#!/usr/bin/env bash
# Starts the live demo server and prints the URL.  Ctrl-C stops it.
cd "$(dirname "$0")/.."
[ -x build/nbodyforge_server ] || { echo "build first: make build"; exit 1; }
PORT=${1:-8000}
echo "Open  http://localhost:$PORT  in your Windows browser (WSL2 forwards localhost automatically)."
echo "If the page does not load see docs/TROUBLESHOOTING.md (try: scripts/run_demo.sh 8001)."
export OMP_PROC_BIND=close OMP_PLACES=cores
exec build/nbodyforge_server --port "$PORT" --web web
