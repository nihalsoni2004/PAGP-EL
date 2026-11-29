// nbodyforge_server -- serves the web viewer and streams simulations over WebSocket.
//
//   ./nbodyforge_server --port 8000 --web web [--host 127.0.0.1]
//
// One HTTP port does everything: GET /  -> web/index.html, and an upgrade to
// WebSocket on /ws starts a session. There are no third-party libraries: the
// small WebSocket (RFC 6455) layer below is written for this project.
//
// Binary frame sent to the browser (little endian), type 'NBF1':
//   u32 magic, u32 panel(0=left baseline,1=right), u32 n, u32 step,
//   f32 stepMs, f32 gflopsReal, f32 gflopsEffective(N^2 equivalent), f32 speedup, f32 energyDriftPct
//   then n * (x, y, z, speed) float32
// Octree overlay, type 'NBT1': u32 magic, u32 panel, u32 count, then count*(cx,cy,cz,half) float32.
// Everything else is small JSON text messages.
#include <arpa/inet.h>
#include <fcntl.h>
#include <poll.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <omp.h>
#include <signal.h>
#include <sys/socket.h>
#include <unistd.h>
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <map>
#include <memory>
#include <mutex>
#include <sstream>
#include <string>
#include <thread>
#include <vector>
#include "core/cli.hpp"
#include "core/diagnostics.hpp"
#include "core/ic.hpp"
#include "core/timer.hpp"
#include "engines/engine.hpp"

using namespace nbf;

// ------------------------------------------------------------ SHA-1 + base64
static void sha1(const uint8_t* data, size_t len, uint8_t out[20]) {
  uint32_t h[5] = {0x67452301, 0xEFCDAB89, 0x98BADCFE, 0x10325476, 0xC3D2E1F0};
  std::vector<uint8_t> m(data, data + len);
  m.push_back(0x80);
  while (m.size() % 64 != 56) m.push_back(0);
  uint64_t bits = uint64_t(len) * 8;
  for (int i = 7; i >= 0; --i) m.push_back(uint8_t(bits >> (8 * i)));
  auto rol = [](uint32_t v, int s) { return (v << s) | (v >> (32 - s)); };
  for (size_t off = 0; off < m.size(); off += 64) {
    uint32_t w[80];
    for (int i = 0; i < 16; ++i) w[i] = (uint32_t(m[off + 4 * i]) << 24) | (uint32_t(m[off + 4 * i + 1]) << 16) | (uint32_t(m[off + 4 * i + 2]) << 8) | m[off + 4 * i + 3];
    for (int i = 16; i < 80; ++i) w[i] = rol(w[i - 3] ^ w[i - 8] ^ w[i - 14] ^ w[i - 16], 1);
    uint32_t a = h[0], b = h[1], c = h[2], d = h[3], e = h[4];
    for (int i = 0; i < 80; ++i) {
      uint32_t f, k;
      if (i < 20) { f = (b & c) | (~b & d); k = 0x5A827999; }
      else if (i < 40) { f = b ^ c ^ d; k = 0x6ED9EBA1; }
      else if (i < 60) { f = (b & c) | (b & d) | (c & d); k = 0x8F1BBCDC; }
      else { f = b ^ c ^ d; k = 0xCA62C1D6; }
      uint32_t t = rol(a, 5) + f + e + k + w[i];
      e = d; d = c; c = rol(b, 30); b = a; a = t;
    }
    h[0] += a; h[1] += b; h[2] += c; h[3] += d; h[4] += e;
  }
  for (int i = 0; i < 5; ++i) for (int j = 0; j < 4; ++j) out[4 * i + j] = uint8_t(h[i] >> (24 - 8 * j));
}
static std::string base64(const uint8_t* d, size_t n) {
  static const char* T = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
  std::string o;
  for (size_t i = 0; i < n; i += 3) {
    uint32_t v = d[i] << 16 | (i + 1 < n ? d[i + 1] << 8 : 0) | (i + 2 < n ? d[i + 2] : 0);
    o += T[v >> 18 & 63]; o += T[v >> 12 & 63];
    o += i + 1 < n ? T[v >> 6 & 63] : '='; o += i + 2 < n ? T[v & 63] : '=';
  }
  return o;
}

// ------------------------------------------------------------ socket helpers
static bool sendAll(int fd, const void* buf, size_t n) {
  const char* p = (const char*)buf;
  while (n > 0) {
    ssize_t k = ::send(fd, p, n, MSG_NOSIGNAL);
    if (k <= 0) return false;
    p += k; n -= size_t(k);
  }
  return true;
}
static bool recvAll(int fd, void* buf, size_t n) {
  char* p = (char*)buf;
  while (n > 0) {
    ssize_t k = ::recv(fd, p, n, 0);
    if (k <= 0) return false;
    p += k; n -= size_t(k);
  }
  return true;
}
static bool wsSend(int fd, int opcode, const void* data, size_t len) {
  uint8_t h[10]; size_t hl = 0;
  h[hl++] = uint8_t(0x80 | opcode);
  if (len < 126) h[hl++] = uint8_t(len);
  else if (len < 65536) { h[hl++] = 126; h[hl++] = uint8_t(len >> 8); h[hl++] = uint8_t(len); }
  else { h[hl++] = 127; for (int i = 7; i >= 0; --i) h[hl++] = uint8_t(uint64_t(len) >> (8 * i)); }
  return sendAll(fd, h, hl) && sendAll(fd, data, len);
}
// returns false on close/error. text payload up to 1 MB.
static bool wsRecv(int fd, int& opcode, std::string& payload) {
  for (;;) {
    uint8_t h[2];
    if (!recvAll(fd, h, 2)) return false;
    opcode = h[0] & 0x0F;
    uint64_t len = h[1] & 0x7F;
    if (len == 126) { uint8_t e[2]; if (!recvAll(fd, e, 2)) return false; len = (e[0] << 8) | e[1]; }
    else if (len == 127) { uint8_t e[8]; if (!recvAll(fd, e, 8)) return false; len = 0; for (int i = 0; i < 8; ++i) len = (len << 8) | e[i]; }
    uint8_t mask[4] = {0, 0, 0, 0};
    if ((h[1] & 0x80) && !recvAll(fd, mask, 4)) return false;
    if (len > (1u << 20)) return false;
    payload.resize(len);
    if (len && !recvAll(fd, &payload[0], len)) return false;
    if (h[1] & 0x80) for (size_t i = 0; i < len; ++i) payload[i] ^= char(mask[i & 3]);
    if (opcode == 9) { wsSend(fd, 10, payload.data(), payload.size()); continue; }  // ping -> pong
    if (opcode == 10) continue;
    if (opcode == 8) return false;
    return true;
  }
}

// ------------------------------------------------------------ simulation session
static std::map<std::string, std::string> parseKV(const std::string& s) {
  std::map<std::string, std::string> m;
  std::istringstream in(s);
  std::string tok;
  in >> tok;  // command word
  while (in >> tok) { auto p = tok.find('='); if (p != std::string::npos) m[tok.substr(0, p)] = tok.substr(p + 1); }
  return m;
}

static std::string g_nbf;  // path of the nbf binary (used to start MPI engines)
static double g_baseRate = 0;  // E0 interactions per second, measured once (for the "est." speedup)
static std::mutex g_baseMtx;
static double baselineRate() {
  std::lock_guard<std::mutex> lk(g_baseMtx);
  if (g_baseRate > 0) return g_baseRate;
  Params prm; auto e = makeEngine("E0");
  Particles p = makeIC("plummer", 1200, 1, prm.eps);
  e->init(p, prm);
  e->step();
  double t0 = wallTime(); const int S = 3;
  for (int i = 0; i < S; ++i) e->step();
  g_baseRate = 1200.0 * 1200.0 * S / (wallTime() - t0);
  return g_baseRate;
}

struct Cfg {
  int n = 20000, threads = 4, seed = 1;
  std::string ic = "plummer", engine = "E5";
  double theta = 0.5, dt = 0.01, eps = 0.05;
  bool tree = false;
  int baselineMaxN = 30000;
};

class Session {
 public:
  explicit Session(int fd) : fd_(fd) {}
  ~Session() { stopAll(); }

  void handle(const std::string& msg) {
    std::istringstream in(msg);
    std::string cmd; in >> cmd;
    auto kv = parseKV(msg);
    if (cmd == "start") {
      stopAll();
      cfg_ = Cfg();
      auto get = [&](const char* k, const char* d) { return kv.count(k) ? kv[k] : std::string(d); };
      cfg_.n = std::max(1, std::min(400000, std::atoi(get("n", "20000").c_str())));
      cfg_.ic = get("ic", "plummer"); cfg_.engine = get("engine", "E5");
      cfg_.threads = std::max(1, std::atoi(get("threads", "4").c_str()));
      cfg_.theta = std::atof(get("theta", "0.5").c_str()); cfg_.dt = std::atof(get("dt", "0.01").c_str());
      cfg_.seed = std::atoi(get("seed", "1").c_str()); cfg_.tree = get("tree", "0") == "1";
      cfg_.baselineMaxN = std::atoi(get("baseline_max_n", "30000").c_str());
      startSims();
    } else if (cmd == "pause") { paused_ = true; }
    else if (cmd == "resume") { paused_ = false; }
    else if (cmd == "tree") { std::string a; in >> a; treeFlag_ = a == "1"; }
    else if (cmd == "race") {
      stopAll();
      std::string eng = kv.count("engine") ? kv["engine"] : "E5";
      int n = kv.count("n") ? std::atoi(kv["n"].c_str()) : 8000;
      std::string tl = kv.count("threads") ? kv["threads"] : "1,2,4,8,16";
      stopFlag_ = false;
      raceTh_ = std::thread([this, eng, n, tl] { race(eng, n, tl); });
    }
  }
  void stopAll() {
    stopFlag_ = true;
    if (th_[0].joinable()) th_[0].join();
    if (th_[1].joinable()) th_[1].join();
    if (raceTh_.joinable()) raceTh_.join();
    stopFlag_ = false;
  }
  bool alive() const { return alive_; }

 private:
  void text(const std::string& s) {
    std::lock_guard<std::mutex> lk(sendMtx_);
    if (!wsSend(fd_, 1, s.data(), s.size())) { alive_ = false; stopFlag_ = true; }
  }
  void binary(const std::vector<char>& b) {
    std::lock_guard<std::mutex> lk(sendMtx_);
    if (!wsSend(fd_, 2, b.data(), b.size())) { alive_ = false; stopFlag_ = true; }
  }
  void startSims() {
    paused_ = false; treeFlag_ = cfg_.tree; leftStepSec_ = 0; leftRunning_ = false;
    Params prm; prm.dt = real(cfg_.dt); prm.eps = real(cfg_.eps); prm.theta = real(cfg_.theta); prm.threads = cfg_.threads;
    // dynamic scheduling copes with unequal P/E cores, but the chunk must match the loop:
    //  E5/E6 loop over blocks of 64 targets -> grab 1 block at a time (a chunk of 16 blocks
    //  would leave only ~2 threads busy for N ~ 1000); E3/E10/E11 loop over single targets -> 16.
    prm.sched = "dynamic";
    prm.chunk = (cfg_.engine == "E5" || cfg_.engine == "E6") ? 1 : 16;
    Particles p0 = makeIC(cfg_.ic, cfg_.n, uint64_t(cfg_.seed), cfg_.eps);
    const bool runLeft = cfg_.n <= cfg_.baselineMaxN;
    if (runLeft) {
      leftRunning_ = true;
      Params pl = prm; pl.threads = 1;
      th_[0] = std::thread([this, p0, pl] { simLoop(0, "E0", p0, pl); });
    } else {
      text("{\"type\":\"info\",\"panel\":0,\"msg\":\"baseline E0 skipped: N=" + std::to_string(cfg_.n) + " is too slow for a live panel; speedup is estimated from a measured E0 rate x N^2\"}");
    }
    if (cfg_.engine == "E7" || cfg_.engine == "E8" || cfg_.engine == "E9")
      th_[1] = std::thread([this] { mpiLoop(cfg_); });
    else
      th_[1] = std::thread([this, p0, prm] { simLoop(1, cfg_.engine, p0, prm); });
  }

  // MPI engines need several processes: start `mpirun nbf --stream <fifo>` and forward its frames.
  //   E7 / E8: ranks = threads slider, 1 thread each.  E9: 2 ranks x (threads/2) OpenMP threads.
  void mpiLoop(Cfg cfg) {
    static std::atomic<int> seq{0};
    const std::string fifo = "/tmp/nbodyforge_" + std::to_string(getpid()) + "_" + std::to_string(++seq);
    const std::string log = fifo + ".log";
    unlink(fifo.c_str());
    if (mkfifo(fifo.c_str(), 0600) != 0) { text("{\"type\":\"error\",\"msg\":\"cannot create pipe for MPI engine\"}"); return; }
    int fd = open(fifo.c_str(), O_RDWR | O_NONBLOCK);  // we hold the read end (and a dummy write end: no EOF while waiting)
    int ranks = 1, thr = 1;
    if (cfg.engine == "E9") { ranks = cfg.threads >= 2 ? 2 : 1; thr = std::max(1, cfg.threads / ranks); }
    else { ranks = std::max(1, std::min(cfg.threads, 16)); }
    pid_t pid = fork();
    if (pid == 0) {
      setpgid(0, 0);
      int lf = open(log.c_str(), O_WRONLY | O_CREAT | O_TRUNC, 0600);
      if (lf >= 0) { dup2(lf, 1); dup2(lf, 2); }
      setenv("OMPI_ALLOW_RUN_AS_ROOT", "1", 1); setenv("OMPI_ALLOW_RUN_AS_ROOT_CONFIRM", "1", 1);
      setenv("OMP_PROC_BIND", "false", 1);
      std::vector<std::string> a = {"mpirun", "--oversubscribe", "--bind-to", "none", "-np", std::to_string(ranks), g_nbf, "--engine", cfg.engine,
                                    "--n", std::to_string(cfg.n), "--ic", cfg.ic, "--threads", std::to_string(thr), "--theta", std::to_string(cfg.theta),
                                    "--dt", std::to_string(cfg.dt), "--seed", std::to_string(cfg.seed), "--comm", "ring", "--stream", fifo};
      std::vector<char*> av;
      for (auto& x : a) av.push_back(&x[0]);
      av.push_back(nullptr);
      execvp("mpirun", av.data());
      _exit(127);
    }
    const double rate = baselineRate();
    std::vector<char> acc, chunk(1 << 16);
    bool stopped = false, failed = false;
    while (!stopFlag_ && alive_) {
      if (paused_ != stopped) { kill(-pid, paused_ ? SIGSTOP : SIGCONT); stopped = paused_; }
      int st;
      if (waitpid(pid, &st, WNOHANG) > 0) { failed = true; pid = -1; break; }
      pollfd pf{fd, POLLIN, 0};
      if (poll(&pf, 1, 50) <= 0) continue;
      ssize_t k = read(fd, chunk.data(), chunk.size());
      if (k > 0) acc.insert(acc.end(), chunk.begin(), chunk.begin() + k);
      while (acc.size() >= 4) {
        uint32_t len; std::memcpy(&len, acc.data(), 4);
        if (acc.size() < 4 + size_t(len)) break;
        std::vector<char> frame(acc.begin() + 4, acc.begin() + 4 + len);
        acc.erase(acc.begin(), acc.begin() + 4 + len);
        uint32_t n; std::memcpy(&n, frame.data() + 8, 4);
        float* hf = (float*)(frame.data() + 16);
        double base = (leftRunning_ && leftStepSec_ > 0) ? double(leftStepSec_) : double(n) * n / rate;
        hf[3] = hf[0] > 0 ? float(base / (hf[0] / 1000.0)) : 0.f;  // speedup vs E0
        binary(frame);
      }
    }
    if (failed) {
      std::string msg = "MPI engine stopped. Is mpirun installed? (sudo apt install openmpi-bin)";
      std::ifstream lg(log); std::string line, last;
      while (std::getline(lg, line)) if (!line.empty()) last = line;
      if (!last.empty()) msg += " Last message: " + last;
      for (auto& c : msg) if (c == '"' || c == '\\') c = ' ';
      text("{\"type\":\"error\",\"msg\":\"" + msg + "\"}");
    }
    if (pid > 0) {  // ask the child to stop by closing the pipe, then make sure it is gone
      kill(-pid, SIGCONT);
      close(fd); fd = -1;
      for (int i = 0; i < 30; ++i) { int st; if (waitpid(pid, &st, WNOHANG) > 0) { pid = -1; break; } std::this_thread::sleep_for(std::chrono::milliseconds(50)); }
      if (pid > 0) { kill(-pid, SIGKILL); waitpid(pid, nullptr, 0); }
    }
    if (fd >= 0) close(fd);
    unlink(fifo.c_str()); unlink(log.c_str());
  }

  void simLoop(int panel, const std::string& key, Particles p0, Params prm) {
    omp_set_num_threads(panel == 0 ? 1 : prm.threads);
    auto eng = makeEngine(key);
    if (!eng) { text("{\"type\":\"error\",\"msg\":\"engine " + key + " is not available in this build\"}"); return; }
    try { eng->init(p0, prm); } catch (const std::exception& e) { text(std::string("{\"type\":\"error\",\"msg\":\"") + e.what() + "\"}"); return; }
    const int n = p0.n;
    const int kExactMax = 20000;  // exact O(N^2) energy up to here; a noisy sampled estimate above
    Diag d0 = diagnostics(p0, prm.eps, kExactMax, 4000);
    text(std::string("{\"type\":\"energy\",\"panel\":") + std::to_string(panel) + ",\"exact\":" + (n <= kExactMax ? "true" : "false") + "}");
    double drift = 0, ema = 0, lastSend = 0, lastTree = 0, lastE = wallTime();
    uint32_t step = 0;
    Particles snap;
    std::vector<char> buf;
    std::vector<float> boxes;
    const double rate = baselineRate();
    while (!stopFlag_ && alive_) {
      if (paused_) { std::this_thread::sleep_for(std::chrono::milliseconds(30)); continue; }
      double t0 = wallTime();
      eng->step();
      double dt = wallTime() - t0;
      ++step;
      ema = ema == 0 ? dt : 0.8 * ema + 0.2 * dt;
      if (panel == 0) leftStepSec_ = ema;
      double now = wallTime();
      if (now - lastE > 2.5) {  // energy drift (exact for small N, sampled estimate for big N)
        eng->getState(snap);
        Diag d = diagnostics(snap, prm.eps, kExactMax, 4000);
        drift = (d.etot - d0.etot) / std::fabs(d0.etot) * 100.0;
        lastE = wallTime();
      }
      if (now - lastSend < 0.033) continue;
      eng->getState(snap);
      // speedup vs E0: live left panel if running, otherwise rate-based estimate
      double base = (leftRunning_ && leftStepSec_ > 0) ? double(leftStepSec_) : double(n) * n / rate;
      float speedup = panel == 0 ? 1.0f : float(base / ema);
      double eff = kFlopsPerInteraction * double(n) * n / ema * 1e-9;
      double real_ = eng->flopsPerStep() / ema * 1e-9;
      buf.resize(36 + size_t(n) * 16);
      uint32_t* h = (uint32_t*)buf.data();
      h[0] = 0x3146424E; h[1] = uint32_t(panel); h[2] = uint32_t(n); h[3] = step;
      float* hf = (float*)(buf.data() + 16);
      hf[0] = float(ema * 1000); hf[1] = float(real_); hf[2] = float(eff); hf[3] = speedup; hf[4] = float(drift);
      float* o = (float*)(buf.data() + 36);
      for (int i = 0; i < n; ++i) {
        o[4 * i] = float(snap.x[i]); o[4 * i + 1] = float(snap.y[i]); o[4 * i + 2] = float(snap.z[i]);
        o[4 * i + 3] = std::sqrt(float(snap.vx[i]) * snap.vx[i] + float(snap.vy[i]) * snap.vy[i] + float(snap.vz[i]) * snap.vz[i]);
      }
      binary(buf);
      lastSend = wallTime();
      if (panel == 1 && treeFlag_ && now - lastTree > 0.4 && eng->treeBoxes(boxes, 3, 1500)) {
        std::vector<char> tb(12 + boxes.size() * 4);
        uint32_t* th = (uint32_t*)tb.data();
        th[0] = 0x3154424E; th[1] = 1; th[2] = uint32_t(boxes.size() / 4);
        std::memcpy(tb.data() + 12, boxes.data(), boxes.size() * 4);
        binary(tb);
        lastTree = now;
      }
      if (panel == 1 && !treeFlag_ && lastTree != -1) { lastTree = -1; std::vector<char> tb(12, 0); uint32_t* th = (uint32_t*)tb.data(); th[0] = 0x3154424E; th[1] = 1; th[2] = 0; binary(tb); }
      if (treeFlag_ && lastTree == -1) lastTree = 0;
    }
  }

  // "Scaling race": same simulation with 1,2,4,8,16 threads, one after another.
  void race(const std::string& key, int n, const std::string& list) {
    std::vector<int> ts; { std::stringstream ss(list); std::string t; while (std::getline(ss, t, ',')) if (!t.empty()) ts.push_back(std::atoi(t.c_str())); }
    Params prm; Particles p0 = makeIC("plummer", n, 1, prm.eps);
    double first = 0;
    for (int t : ts) {
      if (stopFlag_ || !alive_) return;
      prm.threads = t; omp_set_num_threads(t);
      if (key == "E7" || key == "E8" || key == "E9") { text("{\"type\":\"error\",\"msg\":\"scaling race needs an OpenMP engine (E2, E5, E6, E11)\"}"); return; }
      auto eng = makeEngine(key);
      if (!eng) { text("{\"type\":\"error\",\"msg\":\"engine not available\"}"); return; }
      eng->init(p0, prm); eng->step();  // warm up
      double t0 = wallTime(); int steps = 0;
      while ((wallTime() - t0 < 1.2 || steps < 2) && steps < 60 && !stopFlag_) { eng->step(); ++steps; }
      double sec = (wallTime() - t0) / std::max(1, steps);
      if (first == 0) first = sec;
      char b[256];
      std::snprintf(b, sizeof b, "{\"type\":\"race\",\"threads\":%d,\"stepMs\":%.3f,\"stepsPerSec\":%.3f,\"speedup\":%.3f,\"n\":%d}", t, sec * 1000, 1.0 / sec, first / sec, n);
      text(b);
    }
    text("{\"type\":\"race_done\"}");
  }

  int fd_;
  std::mutex sendMtx_;
  std::atomic<bool> alive_{true}, stopFlag_{false}, paused_{false}, treeFlag_{false}, leftRunning_{false};
  std::atomic<double> leftStepSec_{0};
  std::thread th_[2], raceTh_;
  Cfg cfg_;
};

// ------------------------------------------------------------ HTTP
static std::string g_web = "web";

static std::string mime(const std::string& p) {
  auto ends = [&](const char* e) { size_t l = std::strlen(e); return p.size() >= l && p.compare(p.size() - l, l, e) == 0; };
  if (ends(".html")) return "text/html; charset=utf-8";
  if (ends(".js")) return "application/javascript";
  if (ends(".css")) return "text/css";
  if (ends(".json")) return "application/json";
  if (ends(".png")) return "image/png";
  if (ends(".mp4")) return "video/mp4";
  return "application/octet-stream";
}

static void serveClient(int fd) {
  int one = 1;
  setsockopt(fd, IPPROTO_TCP, TCP_NODELAY, &one, sizeof one);
  std::string req;
  char c;
  while (req.size() < 16384 && req.find("\r\n\r\n") == std::string::npos) {
    if (::recv(fd, &c, 1, 0) <= 0) { ::close(fd); return; }
    req += c;
  }
  std::istringstream in(req);
  std::string method, path, ver; in >> method >> path >> ver;
  std::string key; bool upgrade = false;
  std::string line;
  std::getline(in, line);
  while (std::getline(in, line)) {
    std::string low = line;
    for (auto& ch : low) ch = char(std::tolower((unsigned char)ch));
    if (low.rfind("upgrade:", 0) == 0 && low.find("websocket") != std::string::npos) upgrade = true;
    if (low.rfind("sec-websocket-key:", 0) == 0) {
      key = line.substr(18);
      while (!key.empty() && (key.front() == ' ')) key.erase(key.begin());
      while (!key.empty() && (key.back() == '\r' || key.back() == ' ')) key.pop_back();
    }
  }
  if (upgrade && !key.empty()) {
    std::string acc = key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11";
    uint8_t dig[20]; sha1((const uint8_t*)acc.data(), acc.size(), dig);
    std::string resp = "HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: " + base64(dig, 20) + "\r\n\r\n";
    sendAll(fd, resp.data(), resp.size());
    Session s(fd);
    std::string msg; int op;
    while (s.alive() && wsRecv(fd, op, msg)) {
      if (op == 1) { try { s.handle(msg); } catch (const std::exception& e) { std::fprintf(stderr, "command error: %s\n", e.what()); } }
    }
    s.stopAll();
    ::close(fd);
    return;
  }
  // static file
  size_t q = path.find('?'); if (q != std::string::npos) path = path.substr(0, q);
  if (path == "/") path = "/index.html";
  std::string body, status = "200 OK", ctype;
  if (path.find("..") != std::string::npos) { status = "403 Forbidden"; body = "forbidden"; ctype = "text/plain"; }
  else {
    std::ifstream f(g_web + path, std::ios::binary);
    if (!f) { status = "404 Not Found"; body = "not found"; ctype = "text/plain"; }
    else { body.assign(std::istreambuf_iterator<char>(f), std::istreambuf_iterator<char>()); ctype = mime(path); }
  }
  std::string head = "HTTP/1.1 " + status + "\r\nContent-Type: " + ctype + "\r\nContent-Length: " + std::to_string(body.size()) + "\r\nCache-Control: no-cache\r\nConnection: close\r\n\r\n";
  sendAll(fd, head.data(), head.size());
  if (method != "HEAD") sendAll(fd, body.data(), body.size());
  ::close(fd);
}

int main(int argc, char** argv) {
  signal(SIGPIPE, SIG_IGN);
  Args a(argc, argv);
  int port = a.num("port", 8000);
  g_web = a.str("web", "web");
  {
    char exe[4096]; ssize_t k = readlink("/proc/self/exe", exe, sizeof exe - 1);
    std::string dir = ".";
    if (k > 0) { exe[k] = 0; dir = exe; dir = dir.substr(0, dir.rfind('/')); }
    g_nbf = a.str("nbf", dir + "/nbf");
  }
  std::string host = a.str("host", "127.0.0.1");
  int ls = socket(AF_INET, SOCK_STREAM, 0);
  int one = 1;
  setsockopt(ls, SOL_SOCKET, SO_REUSEADDR, &one, sizeof one);
  sockaddr_in addr{};
  addr.sin_family = AF_INET; addr.sin_port = htons(uint16_t(port));
  addr.sin_addr.s_addr = inet_addr(host.c_str());
  if (bind(ls, (sockaddr*)&addr, sizeof addr) != 0 || listen(ls, 16) != 0) {
    std::fprintf(stderr, "cannot listen on %s:%d (port busy? try --port 8001)\n", host.c_str(), port);
    return 1;
  }
  std::printf("NBodyForge server ready:  http://localhost:%d   (web dir: %s, %d hardware threads)\n", port, g_web.c_str(), omp_get_max_threads());
  std::fflush(stdout);
  for (;;) {
    int fd = accept(ls, nullptr, nullptr);
    if (fd < 0) continue;
    std::thread(serveClient, fd).detach();
  }
}
