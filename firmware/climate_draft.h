#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <string>
#include <vector>
namespace alcove_display {
struct ClimateEdit {std::string module,target,action;float value;uint32_t edited=0,sent=0,sequence=0;bool dirty=true,waiting=false;};
class ClimateDraft {
 public:
  static ClimateDraft &instance(){static ClimateDraft value;return value;}
  void clear(){edits_.clear();}
  void discard(const std::string &m,const std::string &t){edits_.erase(std::remove_if(edits_.begin(),edits_.end(),[&](const ClimateEdit&e){return e.module==m&&e.target==t;}),edits_.end());}
  void set(const std::string&m,const std::string&t,const std::string&a,float value,uint32_t now){if(m.empty()||t.empty()||!std::isfinite(value)||(a!="temperature"&&a!="low"&&a!="high"))return;for(auto &e:edits_)if(e.module==m&&e.target==t&&e.action==a){e.value=value;e.edited=now;e.dirty=true;return;}if(edits_.size()<64)edits_.push_back({m,t,a,value,now,0,0,true,false});}
  float value(const std::string&m,const std::string&t,const std::string&a,float actual)const{for(const auto&e:edits_)if(e.module==m&&e.target==t&&e.action==a)return e.value;return actual;}
  const ClimateEdit *ready(uint32_t now)const{for(const auto&e:edits_)if(e.dirty&&!e.waiting&&uint32_t(now-e.edited)>=600)return &e;return nullptr;}
  void sent(const ClimateEdit *edit,uint32_t sequence,uint32_t now){for(auto&e:edits_)if(&e==edit){e.dirty=false;e.waiting=true;e.sequence=sequence;e.sent=now;break;}}
  void result(uint32_t sequence,const std::string &status){if(status=="pending")return;for(auto i=edits_.begin();i!=edits_.end();++i)if(i->waiting&&i->sequence==sequence){if(i->dirty){i->waiting=false;i->sequence=0;}else edits_.erase(i);return;}}
  void expire(uint32_t now){edits_.erase(std::remove_if(edits_.begin(),edits_.end(),[&](const ClimateEdit&e){return uint32_t(now-e.edited)>30000;}),edits_.end());}
 private:std::vector<ClimateEdit> edits_;
};
}
