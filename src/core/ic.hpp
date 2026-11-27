// Initial conditions (selectable with --ic).
#pragma once
#include <string>
#include "core/types.hpp"

namespace nbf {

// names: plummer | disk | collision | uniform | solar
// Throws std::invalid_argument for an unknown name.
Particles makeIC(const std::string& name, int n, uint64_t seed, double eps);

// Shift to centre-of-mass frame (zero total momentum, COM at origin).
void recenter(Particles& p);

}  // namespace nbf
