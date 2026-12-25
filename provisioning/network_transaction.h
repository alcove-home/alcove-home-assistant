#pragma once
#include <cstdint>

namespace alcove_setup {
enum class NetworkStage { IDLE, TESTING, RESTORING, CONNECTED, FAILED, CANCELLED };
// Radio supplies current(), connect(config), matches(config), commit(config).
// Only a confirmed candidate may reach commit. Rollback never rewrites storage.
template<class Radio> class NetworkTransaction {
 public:
  using Config=typename Radio::Config;
  explicit NetworkTransaction(Radio &radio):radio_(radio){}
  NetworkStage stage=NetworkStage::IDLE;
  bool previous_recovered=false,storage_failed=false;
  bool active() const {return stage==NetworkStage::TESTING||stage==NetworkStage::RESTORING;}
  bool start(const Config &candidate,uint32_t now) {
    if(active())return false;
    previous_=radio_.current();candidate_=candidate;previous_recovered=false;storage_failed=false;cancelled_=false;
    stage=NetworkStage::TESTING;started_=now;radio_.connect(candidate_);return true;
  }
  void cancel(uint32_t now) {
    if(stage==NetworkStage::TESTING){cancelled_=true;rollback(now);}
    else if(stage==NetworkStage::RESTORING)cancelled_=true;
  }
  void poll(uint32_t now) {
    if(stage==NetworkStage::TESTING) {
      if(radio_.matches(candidate_)){if(radio_.commit(candidate_)){stage=NetworkStage::CONNECTED;clear();}else{storage_failed=true;rollback(now);}}
      else if(uint32_t(now-started_)>=30000)rollback(now);
    } else if(stage==NetworkStage::RESTORING) {
      previous_recovered=radio_.matches(previous_);
      if(previous_recovered||uint32_t(now-started_)>=30000){stage=cancelled_?NetworkStage::CANCELLED:NetworkStage::FAILED;clear();}
    }
  }
 private:
  Radio &radio_;Config previous_{},candidate_{};uint32_t started_=0;bool cancelled_=false;
  void rollback(uint32_t now){stage=NetworkStage::RESTORING;started_=now;radio_.connect(previous_);}
  void clear(){previous_=Config{};candidate_=Config{};}
};
} // namespace alcove_setup
