# NBodyForge -- convenience targets. `make help` lists them.
JOBS ?= $(shell nproc)

.PHONY: quick-ladder accuracy help build build-double test test-double test-mpi test-all bench bench-quick plots docs demo video vec-report clean distclean all

help:
	@echo "make build        - configure + compile (float, AVX2, MPI if found)"
	@echo "make build-double - double-precision build used for validation"
	@echo "make test         - float + double suites, MPI (1,2,4 ranks), web smoke test -> results/tests.txt"
	@echo "make bench        - run all experiments -> results/*.csv  (slow; see docs/README)"
	@echo "make quick-ladder - ~2 min: all 12 engines at N=13000, prints a table (use for slides)"
	@echo "make accuracy    - accuracy of every engine vs E0 -> results/engine_accuracy.csv"
	@echo "make bench-quick  - tiny pipeline check into /tmp (does not touch results/)"
	@echo "make plots        - draw docs/figures/*.png from results/*.csv"
	@echo "make docs         - generate docs/RESULTS.md and docs/REPORT.md from the CSVs"
	@echo "make demo         - start the live web demo on http://localhost:8000"
	@echo "make video        - render docs/demo/collision.mp4"
	@echo "make vec-report   - save compiler auto-vectorisation report"
	@echo "make all          - build, test, bench, plots, docs"

build:
	cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
	cmake --build build -j $(JOBS)

build-double:
	cmake -S . -B build-double -DCMAKE_BUILD_TYPE=Release -DUSE_DOUBLE=ON
	cmake --build build-double -j $(JOBS)

test: build build-double
	./scripts/run_tests.sh

test-double: build-double
	./build-double/test_all | tail -4

test-mpi: build
	@for r in 1 2 4; do echo "== MPI test, $$r ranks =="; mpirun --oversubscribe -np $$r ./build/test_mpi | tail -2; done

test-all: test

bench: build build-double
	python3 scripts/bench.py all

quick-ladder: build
	python3 scripts/bench.py quickladder

accuracy: build
	python3 scripts/engine_accuracy.py

bench-quick: build build-double
	python3 scripts/bench.py all --quick --out /tmp/nbodyforge_quick

plots:
	python3 scripts/make_plots.py

docs:
	python3 scripts/make_docs.py

demo: build
	./scripts/run_demo.sh

video: build
	python3 scripts/render_video.py

vec-report:
	./scripts/vec_report.sh

all: build test bench plots docs

clean:
	rm -rf build build-double build-opt-*

distclean: clean
	rm -rf __pycache__ scripts/__pycache__
