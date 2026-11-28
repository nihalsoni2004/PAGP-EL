#!/usr/bin/env bash
# Runs EVERY experiment and regenerates figures + docs. Takes a while (tens of minutes).
# Tips for clean numbers: plug in the laptop, Windows power mode "Best performance",
# close browsers/IDEs, don't touch the machine while it runs.
set -e
cd "$(dirname "$0")/.."
[ -x build/nbf ] || make build
[ -x build-double/nbf ] || make build-double
python3 scripts/bench.py all "$@"
python3 scripts/make_plots.py
python3 scripts/make_docs.py
echo "All done. See results/*.csv, docs/figures/*.png, docs/RESULTS.md, docs/REPORT.md"
