#!/usr/bin/env bash
# Starts the live demo server and prints the URL.  Ctrl-C stops it.
cd "$(dirname "$0")/.."
[ -x build/nbodyforge_server ] || { echo "build first: make build"; exit 1; }
PORT=${1:-8000}
echo "Open  http://localhost:$PORT  in your Windows browser (WSL2 forwards localhost automatically)."
echo "If the page does not load see docs/TROUBLESHOOTING.md (try: scripts/run_demo.sh 8001)."
# no thread pinning here: on hybrid P/E-core laptops letting the OS place threads is faster in the live demo
exec build/nbodyforge_server --port "$PORT" --web web
