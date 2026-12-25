#pragma once
#include "esphome.h"
#include "network_transaction.h"
#include "network_store.h"
namespace alcove_setup {
class NetworkRadio {
 public:
  using Config=esphome::wifi::WiFiAP;
  Config known_{};NetworkStore store_;bool saved_network=false;
  void initialize(){
    saved_network=false;remember();NetworkStore::Record record;
    if(store_.load(record)){saved_network=true;Config config;config.set_ssid(record.ssid);config.set_password(record.password);config.set_hidden(record.hidden);known_=config;connect(config);}
  }
  void remember(){auto config=esphome::wifi::global_wifi_component->get_sta();if(!config.get_ssid().empty())known_=config;}
  Config current(){remember();return known_;}
  bool can_restore(){return !current().get_ssid().empty();}
  void connect(const Config &config){
    auto *wifi=esphome::wifi::global_wifi_component;
    wifi->disable();wifi->enable();
    // enable() reloads stored credentials; apply the trial AFTER it, otherwise
    // saved Wi-Fi would silently replace a save:false candidate.
    wifi->set_sta(config);wifi->start_connecting(config);
  }
  bool matches(const Config &config){
    auto *wifi=esphome::wifi::global_wifi_component;char ssid[33]{};
    return wifi->is_connected()&&config.get_ssid()==wifi->wifi_ssid_to(ssid);
  }
  bool commit(const Config &config){
    NetworkStore::Record record;
    if(config.get_ssid().size()>32||config.get_password().size()>64)return false;
    memcpy(record.ssid,config.get_ssid().c_str(),config.get_ssid().size());
    memcpy(record.password,config.get_password().c_str(),config.get_password().size());
    record.hidden=config.get_hidden();
    bool saved=store_.save(record);
    volatile char *p=record.password;for(size_t i=0;i<sizeof(record.password);++i)p[i]=0;
    if(saved){known_=config;saved_network=true;}return saved;
  }
};
} // namespace alcove_setup
