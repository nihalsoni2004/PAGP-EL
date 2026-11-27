// MPI validation: run with 1, 2 and 4 ranks (CTest does this). Every rank
// computes the serial reference itself and compares its MPI result with it.
#include <mpi.h>
#include "test_common.hpp"

using namespace tst;

int main(int argc, char** argv) {
  MPI_Init(&argc, &argv);
  int rank, size;
  MPI_Comm_rank(MPI_COMM_WORLD, &rank);
  MPI_Comm_size(MPI_COMM_WORLD, &size);
  Params prm;
  const int steps = kDouble ? 200 : 30;
  for (int n : {300, 3, 1, 37}) {  // 300 not divisible by 4; 3 and 1 are SMALLER than the rank count
    Particles p0 = makeIC("plummer", n, 11, prm.eps);
    Particles ref = runEngine("E0", p0, prm, steps);
    struct Cfg { const char* id; const char* comm; int threads; };
    for (Cfg c : {Cfg{"E7", "", 1}, Cfg{"E8", "", 1}, Cfg{"E9", "ring", 2}, Cfg{"E9", "allgather", 2}}) {
      Params q = prm; q.threads = c.threads; if (*c.comm) q.comm = c.comm;
      Particles out = runEngine(c.id, p0, q, steps);
      double err = posError(out, ref);
      double worst = err;
      MPI_Allreduce(MPI_IN_PLACE, &worst, 1, MPI_DOUBLE, MPI_MAX, MPI_COMM_WORLD);
      check(std::string(c.id) + " " + c.comm + " N=" + std::to_string(n) + " ranks=" + std::to_string(size) + " vs E0", worst < kPosTol && allFinite(out), fmt("err=%.3g (tol %.0e)", worst, kPosTol));
    }
  }
  int fails = printTable(rank);
  MPI_Finalize();
  return fails ? 1 : 0;
}
