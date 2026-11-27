#pragma once
#include <chrono>

namespace nbf {
// Wall-clock seconds from a monotonic clock.
inline double wallTime() {
  using clk = std::chrono::steady_clock;
  return std::chrono::duration<double>(clk::now().time_since_epoch()).count();
}
}  // namespace nbf
