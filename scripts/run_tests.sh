#!/usr/bin/env bash
# Runs the complete validation: float suite, double suite, MPI (1,2,4 ranks), web smoke test.
# Output is also saved in results/tests.txt (it is included in the generated report).
cd "$(dirname "$0")/.."
mkdir -p results
export OMPI_ALLOW_RUN_AS_ROOT=1 OMPI_ALLOW_RUN_AS_ROOT_CONFIRM=1
RC=0
{
  echo "##### float build: unit + validation tests"; ./build/test_all || RC=1
  if [ -x build-double/test_all ]; then echo; echo "##### double build: unit + validation tests (1000-step reference match)"; ./build-double/test_all || RC=1
  else echo "(double build missing: run 'make build-double')"; RC=1; fi
  if [ -x build/test_mpi ]; then
    for r in 1 2 4; do echo; echo "##### MPI tests, $r rank(s)"; mpirun --oversubscribe -np $r ./build/test_mpi || RC=1; done
  else echo "(MPI tests not built: MPI missing)"; fi
  echo; echo "##### web server smoke test"; ./scripts/test_web.sh || RC=1
  echo; [ $RC -eq 0 ] && echo "ALL TEST SUITES PASSED" || echo "SOME TESTS FAILED"
} 2>&1 | tee results/tests.txt
exit ${PIPESTATUS[0]}
