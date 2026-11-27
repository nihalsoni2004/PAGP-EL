// Validation suite for the shared-memory engines and Barnes-Hut.
// Prints a PASS/FAIL table; exit code 1 if anything failed.
#include <stdexcept>
#include "test_common.hpp"

using namespace tst;

int main() {
  const std::string brute[] = {"E1", "E2", "E3", "E4", "E5", "E6"};
  Params prm;  // dt=0.01 eps=0.05
  const int N = 512;
  Particles p0 = makeIC("plummer", N, 1, prm.eps);
  Diag d0 = diagnostics(p0, prm.eps);
  const double eTol = kDouble ? 0.5 : 0.5;          // energy drift limit in percent
  const double pTol = kDouble ? 1e-8 : 1e-4;        // momentum drift limit (fraction of sum m|v|)

  // ---- 1+2. reference match and conservation for brute-force engines -----
  Particles ref = runEngine("E0", p0, prm, kRefSteps);
  {
    Diag d = diagnostics(ref, prm.eps);
    double dr = std::fabs((d.etot - d0.etot) / d0.etot) * 100, pr = std::sqrt(std::pow(d.px - d0.px, 2) + std::pow(d.py - d0.py, 2) + std::pow(d.pz - d0.pz, 2)) / d0.pscale;
    check("conservation E0: energy drift < " + fmt("%.1f%%", eTol), dr < eTol, fmt("drift=%.3g %%", dr));
    check("conservation E0: momentum drift", pr < pTol, fmt("drift=%.3g (limit %.0e)", pr, pTol));
  }
  for (const auto& id : brute) {
    if (!makeEngine(id)) { check("reference " + id, true, "SKIPPED (not built: no AVX2)"); continue; }
    for (int th : {1, 3}) {
      Params q = prm; q.threads = th; q.tile = 100; q.iblock = 40;  // odd sizes on purpose
      if (id == "E3") { q.sched = "dynamic"; q.chunk = 7; }
      Particles out = runEngine(id, p0, q, kRefSteps);
      double err = posError(out, ref);
      check("reference " + id + " threads=" + std::to_string(th) + " vs E0", err < kPosTol, fmt("err=%.3g (tol %.0e)", err, kPosTol));
      Diag d = diagnostics(out, prm.eps);
      double dr = std::fabs((d.etot - d0.etot) / d0.etot) * 100, pr = std::sqrt(std::pow(d.px - d0.px, 2) + std::pow(d.py - d0.py, 2) + std::pow(d.pz - d0.pz, 2)) / d0.pscale;
      check("conservation " + id + " threads=" + std::to_string(th), dr < eTol && pr < pTol, fmt("energy %.3g %%, momentum %.3g", dr, pr));
    }
  }
  // schedules
  for (std::string s : {"static", "dynamic", "guided"}) {
    Params q = prm; q.threads = 4; q.sched = s; q.chunk = 16;
    Particles out = runEngine("E3", p0, q, 20);
    Particles r20 = runEngine("E0", p0, prm, 20);
    double err = posError(out, r20);
    check("E3 schedule=" + s, err < kPosTol, fmt("err=%.3g", err));
  }

  // ---- 3. Barnes-Hut: RMS force error vs theta ------------------------------
  {
    Particles big = makeIC("plummer", 2000, 7, prm.eps);
    auto e0 = makeEngine("E0"); e0->init(big, prm);
    std::vector<real> a0; e0->getAccel(a0);
    double den = 0; for (real v : a0) den += double(v) * v;
    const double lim[4] = {0.01, 0.03, 0.06, 0.15};  // documented RMS limits for theta = .3 .5 .7 1.0
    const double th[4] = {0.3, 0.5, 0.7, 1.0};
    for (int k = 0; k < 4; ++k) {
      Params q = prm; q.theta = real(th[k]); q.threads = 4;
      auto b = makeEngine("E11"); b->init(big, q);
      std::vector<real> ab; b->getAccel(ab);
      double num = 0; for (size_t i = 0; i < ab.size(); ++i) num += (double(ab[i]) - a0[i]) * (double(ab[i]) - a0[i]);
      double rms = std::sqrt(num / den);
      check(fmt("barnes-hut RMS force error theta=%.1f", th[k]), rms < lim[k], fmt("rms=%.3g %% (limit %.1f %%)", rms * 100, lim[k] * 100));
      auto s = makeEngine("E10"); s->init(big, q);
      std::vector<real> as; s->getAccel(as);
      bool same = true; for (size_t i = 0; i < as.size(); ++i) same = same && as[i] == ab[i];
      check(fmt("E10 == E11 forces bitwise theta=%.1f", th[k]), same, "serial and parallel tree give identical forces");
    }
    // theta -> 0 must converge to brute force
    Params q = prm; q.theta = real(0.01);
    auto b = makeEngine("E10"); b->init(big, q);
    std::vector<real> ab; b->getAccel(ab);
    double num = 0; for (size_t i = 0; i < ab.size(); ++i) num += (double(ab[i]) - a0[i]) * (double(ab[i]) - a0[i]);
    check("barnes-hut theta=0.01 ~ brute force", std::sqrt(num / den) < (kDouble ? 1e-8 : 1e-4), fmt("rms=%.3g", std::sqrt(num / den)));
    // trajectories: energy / momentum
    Params qq = prm; qq.theta = real(0.5);
    Particles out = runEngine("E11", p0, qq, kRefSteps);
    Diag d = diagnostics(out, prm.eps);
    double dr = std::fabs((d.etot - d0.etot) / d0.etot) * 100, pr = std::sqrt(std::pow(d.px - d0.px, 2) + std::pow(d.py - d0.py, 2) + std::pow(d.pz - d0.pz, 2)) / d0.pscale;
    check("conservation barnes-hut theta=0.5 (energy < 2%, momentum < 5%)", dr < 2.0 && pr < 0.05, fmt("energy %.3g %%, momentum %.3g", dr, pr));
  }

  // ---- 4. determinism -----------------------------------------------------
  {
    Particles a = makeIC("plummer", 300, 5, prm.eps), b = makeIC("plummer", 300, 5, prm.eps), c = makeIC("plummer", 300, 6, prm.eps);
    check("IC deterministic for equal seed", a.x == b.x && a.vz == b.vz && a.m == b.m);
    check("IC differs for different seed", a.x != c.x);
    for (std::string id : {"E0", "E1", "E10", "E2", "E3", "E4", "E5", "E6", "E11"}) {
      if (!makeEngine(id)) continue;
      Params q = prm; q.threads = 4; q.theta = real(0.5);
      Particles r1 = runEngine(id, a, q, 20), r2 = runEngine(id, a, q, 20);
      bool same = r1.x == r2.x && r1.y == r2.y && r1.z == r2.z;
      check("determinism " + id + " (same seed twice)", same, same ? "bitwise identical" : "DIFFERENT");
    }
  }

  // ---- 5. edge cases --------------------------------------------------------
  {
    for (std::string id : {"E0", "E1", "E2", "E3", "E4", "E5", "E6", "E10", "E11"}) {
      if (!makeEngine(id)) continue;
      Params q = prm; q.threads = 8; q.theta = real(0.01);
      bool ok = true; std::string why;
      // N=0, N=1 : no crash, finite
      for (int n : {0, 1}) {
        Particles p = makeIC("plummer", n, 1, prm.eps);
        Particles o = runEngine(id, p, q, 5);
        ok = ok && o.n == n && allFinite(o);
      }
      // N=1 at rest stays at rest (no self force)
      { Particles p; p.resize(1); p.m[0] = 1; p.x[0] = 1;
        Particles o = runEngine(id, p, q, 10);
        ok = ok && o.x[0] == real(1) && o.vx[0] == 0; }
      // sizes around the SIMD width, and N smaller than thread count
      for (int n : {2, 3, 7, 8, 9, 15, 17, 33}) {
        Particles p = makeIC("uniform", n, 3, prm.eps);
        Particles r = runEngine("E0", p, q, 10), o = runEngine(id, p, q, 10);
        double err = posError(o, r);
        double tol = (id == "E10" || id == "E11") ? 1e-2 : kPosTol;
        if (!(err < tol)) { ok = false; why += fmt(" n=%.0f err=%.2g", n, err); }
      }
      // zero masses: half the particles are test particles
      { Particles p = makeIC("plummer", 100, 4, prm.eps);
        for (int i = 0; i < 100; i += 2) p.m[i] = 0;
        Particles r = runEngine("E0", p, q, 10), o = runEngine(id, p, q, 10);
        double err = posError(o, r);
        ok = ok && allFinite(o) && err < ((id == "E10" || id == "E11") ? 1e-2 : kPosTol);
        // all masses zero: nothing may accelerate
        for (int i = 0; i < 100; ++i) { p.m[i] = 0; p.vx[i] = p.vy[i] = p.vz[i] = 0; }
        Particles z = runEngine(id, p, q, 10);
        for (int i = 0; i < 100; ++i) ok = ok && z.vx[i] == 0 && z.x[i] == p.x[i]; }
      check("edge cases " + id + " (N=0,1,2..33, threads>N, zero masses)", ok, why);
    }
    bool threw = false;
    try { Params q = prm; q.eps = 0; auto e = makeEngine("E1"); e->init(makeIC("plummer", 10, 1, 0.05), q); } catch (const std::invalid_argument&) { threw = true; }
    check("eps <= 0 is rejected", threw);
  }

  // ---- 6. initial conditions ---------------------------------------------
  for (std::string ic : {"plummer", "disk", "collision", "uniform", "solar"}) {
    Particles p = makeIC(ic, 1000, 2, prm.eps);
    Diag d = diagnostics(p, prm.eps);
    double M = 0, cx = 0; for (int i = 0; i < p.n; ++i) { M += p.m[i]; cx += p.m[i] * p.x[i]; }
    bool ok = allFinite(p) && M > 0 && std::fabs(cx / M) < 1e-4 && std::sqrt(d.px * d.px + d.py * d.py + d.pz * d.pz) < 1e-4 * std::max(1e-9, d.pscale) + 1e-6;
    check("initial condition '" + ic + "' sane (finite, COM at rest)", ok, fmt("E=%.4g", d.etot));
  }
  {  // solar: heavy sun + light planets must conserve energy tightly
    Params q = prm; q.eps = real(0.01); q.dt = real(0.002);
    Particles p = makeIC("solar", 9, 1, q.eps);
    Particles o = runEngine("E1", p, q, 3000);
    Diag a = diagnostics(p, q.eps), b = diagnostics(o, q.eps);
    double dr = std::fabs((b.etot - a.etot) / a.etot) * 100;
    check("solar system energy drift < 0.1 %", dr < 0.1, fmt("%.3g %%", dr));
  }
  return printTable() ? 1 : 0;
}
