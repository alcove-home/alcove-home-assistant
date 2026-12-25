#pragma once
#include <cstdint>
#include <string>
namespace alcove_setup {
// One online guess per admitted handshake, including abandoned handshakes.
// A spent/expired code requires a physical reboot; it never renews remotely.
struct PairingGate {
  uint32_t opened=0, started=0, granted=0;
  unsigned attempts=0;
  bool active=false;
  std::string handshake, grant;
  void init(uint32_t now){opened=now;attempts=0;active=false;handshake.clear();grant.clear();}
  bool available(uint32_t now)const{return attempts<5&&uint32_t(now-opened)<300000;}
  bool begin(const std::string &session,uint32_t now){
    if(!available(now)||(active&&uint32_t(now-started)<120000))return false;
    ++attempts;started=now;active=true;handshake=session;grant.clear();return true;
  }
  bool proof_allowed(const std::string &session,uint32_t now)const{
    return active&&handshake==session&&uint32_t(now-started)<120000&&uint32_t(now-opened)<300000;
  }
  void finish(bool success,uint32_t now){active=false;if(success){grant=handshake;granted=now;}handshake.clear();}
  bool authorized(const std::string &session,uint32_t now)const{return !grant.empty()&&session==grant&&uint32_t(now-granted)<120000;}
  void consume(){grant.clear();}
};
}
