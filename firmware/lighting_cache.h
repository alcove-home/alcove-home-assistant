#pragma once
#include <string>
#include <vector>
#include <cstdint>
namespace alcove_display {
struct LightFrame {std::string slot,payload;uint32_t received;};
class LightingCache {
 public:
  static LightingCache &instance(){static LightingCache c;return c;}
  void put(const std::string &slot,const std::string &payload,uint32_t now){
    for(auto &f:frames_)if(f.slot==slot){f.payload=payload;f.received=now;return;}
    if(frames_.size()>=24)frames_.erase(frames_.begin());
    frames_.push_back({slot,payload,now});
  }
  const LightFrame *get(const std::string &slot)const{for(const auto &f:frames_)if(f.slot==slot)return &f;return nullptr;}
 private: std::vector<LightFrame> frames_;
};
}
