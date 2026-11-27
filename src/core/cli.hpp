// Tiny command line parser:  --key value   or   --flag
#pragma once
#include <cstdlib>
#include <map>
#include <string>

namespace nbf {

class Args {
 public:
  Args(int argc, char** argv) {
    for (int i = 1; i < argc; ++i) {
      std::string a = argv[i];
      if (a.rfind("--", 0) != 0) continue;
      std::string key = a.substr(2);
      std::string val = "1";
      if (i + 1 < argc) {
        std::string nx = argv[i + 1];
        if (nx.rfind("--", 0) != 0) { val = nx; ++i; }
      }
      kv_[key] = val;
    }
  }
  bool has(const std::string& k) const { return kv_.count(k) > 0; }
  std::string str(const std::string& k, const std::string& d) const {
    auto it = kv_.find(k); return it == kv_.end() ? d : it->second;
  }
  int num(const std::string& k, int d) const {
    auto it = kv_.find(k); return it == kv_.end() ? d : std::atoi(it->second.c_str());
  }
  double dbl(const std::string& k, double d) const {
    auto it = kv_.find(k); return it == kv_.end() ? d : std::atof(it->second.c_str());
  }

 private:
  std::map<std::string, std::string> kv_;
};

}  // namespace nbf
