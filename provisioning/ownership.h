#pragma once
#include "esphome.h"
#include "nvs.h"
#include "esp_random.h"
#include "bootloader_random.h"
#include "pairing_gate.h"
#include <array>
#include <cstring>
#include <string>

namespace alcove_setup {
// The five-character code authenticates SRP, never derives the Noise key.
// Noise bootstrap and final owner keys remain independently random 256-bit values.
class Ownership {
 public:
  struct Record {uint32_t version=1;uint8_t key[32]{};char session[33]{};};
  Record record{};std::array<uint8_t,32> closed_key{},pending_key{};
  bool ready=false,owned=false,pending=false,allowed=false,storage_error=false;
  uint32_t requested_at=0,revision=0;
  std::string code;PairingGate gate;bool code_shown=false;
  static Ownership &instance(){static Ownership value;return value;}
  static bool token_valid(const std::string &s){return s.size()==32&&s.find_first_not_of("0123456789abcdef")==std::string::npos;}
  void init(esphome::api::APIServer *api) {
    // P4 has no local RF entropy; this build has no ADC consumers. Enable the
    // documented SAR entropy source for key generation, then release it.
    struct Entropy {Entropy(){bootloader_random_enable();}~Entropy(){bootloader_random_disable();}} entropy;
    esp_fill_random(closed_key.data(),closed_key.size());api->set_noise_psk(closed_key.data());
    nvs_handle_t handle;auto err=nvs_open("alcove_owner",NVS_READONLY,&handle);
    bool fresh=err==ESP_ERR_NVS_NOT_FOUND;
    if(err==ESP_OK) {
      size_t size=sizeof(record);err=nvs_get_blob(handle,"owner_v1",&record,&size);nvs_close(handle);
      fresh=err==ESP_ERR_NVS_NOT_FOUND;
      if(!fresh&&(err!=ESP_OK||size!=sizeof(record)||record.version!=1||record.session[32]||!token_valid(record.session)))return;
      if(!fresh){bool nonzero=false;for(auto b:record.key)nonzero|=b!=0;if(!nonzero)return;owned=true;}
    } else if(!fresh)return;
    if(fresh){
      record=Record{};memcpy(record.key,closed_key.data(),32);
      uint8_t random[5];esp_fill_random(random,sizeof(random));
      const char *alphabet="23456789ABCDEFGHJKLMNPQRSTUVWXYZ";
      for(auto value:random)code+=alphabet[value&31];
      gate.init(esphome::millis());
    }
    api->set_noise_psk(record.key);ready=true;revision++;
  }
  std::string number()const {
    char out[7];unsigned long n=strtoul(std::string(record.session,8).c_str(),nullptr,16)%1000000;
    snprintf(out,sizeof(out),"%06lu",n);return out;
  }
  std::string status(const std::string &session)const {
    if(!ready)return "unavailable";
    if(session!=record.session)return owned?"owned":"idle";
    if(storage_error)return "storage_error";
    return owned?"approved":pending?"pending":"declined";
  }
  void request(const std::string &session,const std::string &owner_key,uint32_t now) {
    if(!ready||owned||!allowed||!token_valid(session)||!gate.authorized(session,now))return;
    if(owner_key.size()!=64||owner_key.find_first_not_of("0123456789abcdef")!=std::string::npos||owner_key==std::string(64,'0'))return;
    if(pending)return; // A second requester cannot replace the visible request.
    for(size_t i=0;i<32;i++)pending_key[i]=strtoul(owner_key.substr(i*2,2).c_str(),nullptr,16);
    gate.consume();memcpy(record.session,session.c_str(),33);pending=true;storage_error=false;requested_at=now;revision++;
  }
  void poll(uint32_t now){if(pending&&uint32_t(now-requested_at)>=120000){pending=false;revision++;}}
  void decline(){if(pending){pending=false;revision++;}}
  // Local physical confirmation only. Never exposed as an API action.
  bool reset_pairing() {
    nvs_handle_t handle;auto err=nvs_open("alcove_owner",NVS_READWRITE,&handle);
    if(err==ESP_OK){
      err=nvs_erase_key(handle,"owner_v1");
      if(err==ESP_ERR_NVS_NOT_FOUND)err=ESP_OK;
      if(err==ESP_OK)err=nvs_commit(handle);
      nvs_close(handle);
    }
    if(err!=ESP_OK){storage_error=true;return false;}
    // Block existing authenticated clients until the immediate reboot closes them.
    ready=false;owned=false;pending=false;allowed=false;
    pending_key.fill(0);record=Record{};code.clear();gate.consume();revision++;
    return true;
  }
  bool approve(uint32_t now) {
    poll(now);if(!ready||!pending||!allowed||owned)return false;
    Record approved=record;memcpy(approved.key,pending_key.data(),32);
    nvs_handle_t handle;auto err=nvs_open("alcove_owner",NVS_READWRITE,&handle);
    if(err==ESP_OK){err=nvs_set_blob(handle,"owner_v1",&approved,sizeof(approved));if(err==ESP_OK)err=nvs_commit(handle);nvs_close(handle);}
    if(err!=ESP_OK){storage_error=true;pending=false;revision++;return false;}
    record=approved;owned=true;pending=false;code.clear();pending_key.fill(0);revision++;return true;
  }
};
}
