// Small MPI helpers: block partition of particles over ranks.
#pragma once
#ifdef NBF_MPI
#include <mpi.h>
#include <vector>
#include "core/types.hpp"

namespace nbf {

inline MPI_Datatype mpiReal() { return kDouble ? MPI_DOUBLE : MPI_FLOAT; }

// Rank r owns particles [displs[r], displs[r]+counts[r]). Sizes differ by at most 1.
struct Partition {
  int rank = 0, size = 1;
  std::vector<int> counts, displs;
  void make(int n, MPI_Comm comm) {
    MPI_Comm_rank(comm, &rank);
    MPI_Comm_size(comm, &size);
    counts.assign(size, 0); displs.assign(size, 0);
    int base = n / size, rem = n % size, off = 0;
    for (int r = 0; r < size; ++r) {
      counts[r] = base + (r < rem ? 1 : 0);
      displs[r] = off;
      off += counts[r];
    }
  }
  int lo() const { return displs[rank]; }
  int cnt() const { return counts[rank]; }
};

}  // namespace nbf
#endif
