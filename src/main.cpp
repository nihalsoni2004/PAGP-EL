// nbf -- command line driver: run one engine, time it, validate energy, write CSV.
//
// Example:  nbf --engine E5 --n 20000 --steps 20 --threads 8 --reps 5 --csv results/x.csv
#include <omp.h>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <csignal>
#include <ctime>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include "core/cli.hpp"
#include "core/diagnostics.hpp"
#include "core/ic.hpp"
#include "core/timer.hpp"
#include "engines/engine.hpp"
#ifdef NBF_MPI
#include <mpi.h>
#endif
#ifndef NBF_GIT_COMMIT
#define NBF_GIT_COMMIT "unknown"
#endif

using namespace nbf;

static double median(std::vector<double> v) {
  std::sort(v.begin(), v.end());
  size_t k = v.size();
  return k % 2 ? v[k / 2] : 0.5 * (v[k / 2 - 1] + v[k / 2]);
}

// Streaming mode for the web demo: run forever and write frames to a FIFO (rank 0 only).
// Frame = u32 length + the same "NBF1" binary frame the server sends to the browser.
// MPI engines cannot run inside the server process, so the server starts `mpirun nbf --stream`.
static void runStream(IEngine& eng, const Particles& p0, const Params& prm, const std::string& fifo, int rank) {
  std::signal(SIGPIPE, SIG_IGN);
  eng.init(p0, prm);
  std::FILE* f = rank == 0 ? std::fopen(fifo.c_str(), "wb") : nullptr;
  const int n = p0.n;
  Diag d0 = diagnostics(p0, prm.eps, 20000, 4000);
  double ema = 0, lastSend = 0, lastE = wallTime(), drift = 0;
  uint32_t step = 0;
  Particles snap;
  std::vector<char> buf;
  for (;;) {
    double t0 = wallTime();
    eng.step();
    double dt = wallTime() - t0;
    ++step;
    int ctl[2] = {0, 0};
    if (rank == 0) {
      ema = ema == 0 ? dt : 0.8 * ema + 0.2 * dt;
      double now = wallTime();
      ctl[0] = now - lastSend >= 0.033; ctl[1] = now - lastE > 2.5;
    }
#ifdef NBF_MPI
    MPI_Bcast(ctl, 2, MPI_INT, 0, MPI_COMM_WORLD);
#endif
    int stop = 0;
    if (ctl[0] || ctl[1]) {
      eng.getState(snap);  // collective for MPI engines: every rank must call it
      if (rank == 0) {
        if (ctl[1]) { Diag d = diagnostics(snap, prm.eps, 20000, 4000); drift = (d.etot - d0.etot) / std::fabs(d0.etot) * 100.0; lastE = wallTime(); }
        if (ctl[0]) {
          buf.resize(4 + 36 + size_t(n) * 16);
          uint32_t* h = (uint32_t*)buf.data();
          h[0] = 36 + uint32_t(n) * 16; h[1] = 0x3146424E; h[2] = 1; h[3] = uint32_t(n); h[4] = step;
          float* hf = (float*)(buf.data() + 20);
          hf[0] = float(ema * 1000); hf[1] = float(eng.flopsPerStep() / ema * 1e-9);
          hf[2] = float(kFlopsPerInteraction * double(n) * n / ema * 1e-9); hf[3] = 0.f; hf[4] = float(drift);
          float* o = (float*)(buf.data() + 40);
          for (int i = 0; i < n; ++i) {
            o[4 * i] = float(snap.x[i]); o[4 * i + 1] = float(snap.y[i]); o[4 * i + 2] = float(snap.z[i]);
            o[4 * i + 3] = std::sqrt(float(snap.vx[i]) * snap.vx[i] + float(snap.vy[i]) * snap.vy[i] + float(snap.vz[i]) * snap.vz[i]);
          }
          if (std::fwrite(buf.data(), 1, buf.size(), f) != buf.size() || std::fflush(f) != 0) stop = 1;  // server closed the pipe
          lastSend = wallTime();
        }
      }
    }
#ifdef NBF_MPI
    MPI_Bcast(&stop, 1, MPI_INT, 0, MPI_COMM_WORLD);
#endif
    if (stop) break;
  }
  if (f) std::fclose(f);
}

int main(int argc, char** argv) {
  int rank = 0, ranks = 1;
#ifdef NBF_MPI
  int provided;
  MPI_Init_thread(&argc, &argv, MPI_THREAD_FUNNELED, &provided);
  MPI_Comm_rank(MPI_COMM_WORLD, &rank);
  MPI_Comm_size(MPI_COMM_WORLD, &ranks);
#endif
  int rc = 0;
  try {
    Args a(argc, argv);
    if (a.has("list")) {
      if (rank == 0)
        for (auto& e : listEngines())
          std::printf("%-4s %-20s %s%s\n", e.id.c_str(), e.name.c_str(), e.description.c_str(), e.available ? "" : "  [not built]");
    } else {
      const std::string ename = a.str("engine", "E1"), ic = a.str("ic", "plummer");
      const int n = a.num("n", 2000), steps = a.num("steps", 10), reps = a.num("reps", 5);
      const uint64_t seed = uint64_t(a.num("seed", 1));
      Params prm;
      prm.dt = real(a.dbl("dt", 0.01)); prm.eps = real(a.dbl("eps", 0.05));
      prm.theta = real(a.dbl("theta", 0.5));
      prm.threads = a.num("threads", 1); prm.tile = a.num("tile", 1024); prm.iblock = a.num("iblock", 128);
      prm.sched = a.str("sched", "static"); prm.chunk = a.num("chunk", 64); prm.comm = a.str("comm", "ring");

      auto eng = makeEngine(ename);
      if (!eng) throw std::runtime_error("engine '" + ename + "' unknown or not built (try --list)");
      Particles p0 = makeIC(ic, n, seed, prm.eps);
      const int maxExact = a.has("exact-energy") ? 1000000000 : 6000;  // force the exact O(N^2) energy
      Diag d0 = diagnostics(p0, prm.eps, maxExact);

      if (a.has("stream")) {
        runStream(*eng, p0, prm, a.str("stream", ""), rank);
      } else if (a.has("dump")) {  // Optional trajectory dump for scripts/render_video.py
        std::ofstream f(a.str("dump", "frames.bin"), std::ios::binary);
        const int every = a.num("dump-every", 5);
        eng->init(p0, prm);
        int32_t nn = n;
        if (rank == 0) f.write((const char*)&nn, 4);
        Particles s;
        for (int t = 0; t <= steps; ++t) {
          if (t % every == 0) {
            eng->getState(s);
            if (rank == 0) {
              std::vector<float> buf(3 * size_t(n));
              for (int i = 0; i < n; ++i) { buf[3 * i] = float(s.x[i]); buf[3 * i + 1] = float(s.y[i]); buf[3 * i + 2] = float(s.z[i]); }
              f.write((const char*)buf.data(), buf.size() * 4);
            }
          }
          if (t < steps) eng->step();
        }
        if (rank == 0) std::printf("wrote %d steps\n", steps);
      } else {
        // 1 warm-up run (discarded) + `reps` timed runs, each from a fresh start
        std::vector<double> secs, comms;
        double flops = 0;
        for (int r = -1; r < reps; ++r) {
          eng->init(p0, prm);
#ifdef NBF_MPI
          MPI_Barrier(MPI_COMM_WORLD);
#endif
          double t0 = wallTime();
          for (int s = 0; s < steps; ++s) eng->step();
#ifdef NBF_MPI
          MPI_Barrier(MPI_COMM_WORLD);
#endif
          double t1 = wallTime();
          if (r >= 0) { secs.push_back(t1 - t0); comms.push_back(eng->commSeconds()); }
          flops = eng->flopsPerStep();
        }
        double med = median(secs), mn = *std::min_element(secs.begin(), secs.end()), mx = *std::max_element(secs.begin(), secs.end());
        double gflops = flops * steps / med * 1e-9, ips = flops / kFlopsPerInteraction * steps / med;

        double drift = std::nan(""), pdrift = std::nan("");
        if (a.has("energy")) {
          // untimed: run once more and compare energy/momentum with the start
          eng->init(p0, prm);
          for (int s = 0; s < steps; ++s) eng->step();
          Particles end; eng->getState(end);
          Diag d1 = diagnostics(end, prm.eps, maxExact);
          drift = std::fabs((d1.etot - d0.etot) / d0.etot) * 100.0;
          pdrift = std::sqrt(std::pow(d1.px - d0.px, 2) + std::pow(d1.py - d0.py, 2) + std::pow(d1.pz - d0.pz, 2)) / std::max(1e-300, d0.pscale) * 100.0;
        }
        // RMS relative force error versus the exact brute-force sum (untimed)
        double ferr = std::nan("");
        if (a.has("force-error")) {
          eng->init(p0, prm);
          std::vector<real> af, ar;
          eng->getAccel(af);
          auto refEng = makeEngine("E1");
          Params one = prm; one.threads = 1;
          refEng->init(p0, one);
          refEng->getAccel(ar);
          double num = 0, den = 0;
          for (size_t i = 0; i < ar.size(); ++i) { num += (double(af[i]) - ar[i]) * (double(af[i]) - ar[i]); den += double(ar[i]) * ar[i]; }
          ferr = den > 0 ? std::sqrt(num / den) * 100.0 : 0.0;
        }
        // final positions as doubles (used by the float-vs-double precision study)
        if (a.has("save-final")) {
          eng->init(p0, prm);
          for (int s = 0; s < steps; ++s) eng->step();
          Particles end; eng->getState(end);
          if (rank == 0) {
            std::ofstream f(a.str("save-final", "final.bin"), std::ios::binary);
            std::vector<double> buf(3 * size_t(n));
            for (int i = 0; i < n; ++i) { buf[3 * i] = end.x[i]; buf[3 * i + 1] = end.y[i]; buf[3 * i + 2] = end.z[i]; }
            f.write((const char*)buf.data(), buf.size() * 8);
          }
        }
        if (rank == 0) {
          std::printf("engine=%s (%s) N=%d ic=%s steps=%d threads=%d ranks=%d precision=%s\n", ename.c_str(), eng->name().c_str(), n, ic.c_str(), steps, prm.threads, ranks, kDouble ? "double" : "float");
          std::printf("  time/run: median %.4f s  min %.4f  max %.4f   (%d reps, warm-up discarded)\n", med, mn, mx, reps);
          std::printf("  %.2f GFLOP/s   %.3e interactions/s   comm %.4f s\n", gflops, ips, median(comms));
          if (a.has("force-error")) std::printf("  RMS force error vs brute force: %.4g %%\n", ferr);
          if (a.has("energy")) std::printf("  energy drift %.4g %%   momentum drift %.4g %% of sum(m|v|)\n", drift, pdrift);
          if (a.has("csv")) {
            const std::string path = a.str("csv", "");
            bool fresh = !std::ifstream(path).good();
            std::ofstream f(path, std::ios::app);
            if (fresh)
              f << "engine,N,threads,ranks,steps,theta,tile,seconds_median,seconds_min,seconds_max,gflops,interactions_per_sec,speedup_vs_E0,efficiency,git_commit,timestamp,comm_seconds,sched,chunk,ic,precision,energy_drift_pct,momentum_drift_pct,tag,force_rms_error_pct\n";
            char ts[32]; std::time_t now = std::time(nullptr); std::strftime(ts, sizeof ts, "%Y-%m-%dT%H:%M:%S", std::localtime(&now));
            char row[1024];
            std::snprintf(row, sizeof row, "%s,%d,%d,%d,%d,%g,%d,%.6f,%.6f,%.6f,%.4f,%.6e,,,%s,%s,%.6f,%s,%d,%s,%s,%g,%g,%s,%g\n", ename.c_str(), n, prm.threads, ranks, steps, double(prm.theta), prm.tile, med, mn, mx, gflops, ips, NBF_GIT_COMMIT, ts, median(comms), prm.sched.c_str(), prm.chunk, ic.c_str(), kDouble ? "double" : "float", drift, pdrift, a.str("tag", "").c_str(), ferr);
            f << row;
          }
        }
      }
    }
  } catch (const std::exception& e) {
    if (rank == 0) std::fprintf(stderr, "error: %s\n", e.what());
    rc = 1;
  }
#ifdef NBF_MPI
  MPI_Finalize();
#endif
  return rc;
}
