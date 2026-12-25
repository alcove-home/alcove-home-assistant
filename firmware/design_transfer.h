#pragma once
#include <string>
#include <cstdint>
namespace alcove_display {
class DesignTransfer {
 public:
  static DesignTransfer &instance(){static DesignTransfer s;return s;}
  std::string data,transfer;uint32_t touched=0;size_t expected=0;
  void clear(){data.clear();transfer.clear();expected=0;}
  bool append(const std::string &key,int offset,int total,const std::string &part,uint32_t now,std::string &complete){
    complete.clear();
    if(key.size()!=32||offset<0||total<=0||total>65536||part.empty()||part.size()>4096){clear();return false;}
    if(offset==0){clear();transfer=key;expected=total;touched=now;}
    if(key!=transfer||size_t(total)!=expected||size_t(offset)!=data.size()||uint32_t(now-touched)>30000||data.size()+part.size()>expected){clear();return false;}
    data+=part;touched=now;
    if(data.size()==expected){complete=std::move(data);clear();return true;}
    return false;
  }
};
}
