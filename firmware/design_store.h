#pragma once
#include "nvs.h"
#include <string>
#include <cstdint>
namespace alcove_display {
// Separate from Wi-Fi and ownership. A candidate never overwrites last good
// until the running renderer has survived the health window.
class DesignStore {
 public:
  static DesignStore &instance(){static DesignStore value;return value;}
  bool recovery=false,storage_error=false,trial=false,restoring=false;
  uint32_t trial_started=0,boot_started=0;
  uint8_t failures=0,ignored=0;
  uint64_t blocked_hash=0,trial_hash=0,good_hash=0;
  int rotation_=-1,factory_rotation_=-1;
  static uint64_t fingerprint(const std::string &v){uint64_t h=14695981039346656037ULL;for(unsigned char c:v)h=(h^c)*1099511628211ULL;return h;}
  void begin(uint32_t now){
    boot_started=now;nvs_handle_t h;
    if(nvs_open("alcove_design",NVS_READWRITE,&h)!=ESP_OK){recovery=storage_error=true;return;}
    nvs_get_u8(h,"boot_fail",&failures);nvs_get_u8(h,"ignore_v1",&ignored);
    uint8_t active=0;nvs_get_u8(h,"recovery",&active);
    size_t n=0;bool interrupted=nvs_get_blob(h,"trial_v1",nullptr,&n)==ESP_OK&&n>0;
    if(interrupted){auto failed=read("trial_v1"),good=read("layout_v1");if(!good.empty()&&failed==good){interrupted=false;nvs_erase_key(h,"trial_v1");}else blocked_hash=fingerprint(failed);}
    else {size_t bytes=sizeof(blocked_hash);nvs_get_blob(h,"blocked_hash",&blocked_hash,&bytes);}
    recovery=active||interrupted||failures>=2;
    if(failures<255)failures++;
    auto e=nvs_set_u8(h,"boot_fail",failures);
    if(interrupted&&e==ESP_OK)e=nvs_set_blob(h,"blocked_hash",&blocked_hash,sizeof(blocked_hash));
    if(recovery&&e==ESP_OK)e=nvs_set_u8(h,"recovery",1);
    if(e==ESP_OK)e=nvs_commit(h);nvs_close(h);
    if(e!=ESP_OK)recovery=storage_error=true;
  }
  // Kept apart from the layout: setup, recovery and a clean display must still follow the mounting.
  int rotation(){
    if(rotation_<0){uint8_t quarters=0;nvs_handle_t h;if(nvs_open("alcove_design",NVS_READONLY,&h)==ESP_OK){nvs_get_u8(h,"rotation",&quarters);nvs_close(h);}rotation_=quarters*90;}
    return rotation_;
  }
  // Which way up this unit was built, written once by the factory flasher. The Designer's rotation is added
  // to it. It has its own namespace so that erasing the display does not turn the screen.
  int factory_rotation(){
    if(factory_rotation_<0){uint8_t quarters=0;nvs_handle_t h;if(nvs_open("alcove_factory",NVS_READONLY,&h)==ESP_OK){nvs_get_u8(h,"rotation",&quarters);nvs_close(h);}factory_rotation_=quarters<4?quarters*90:0;}
    return factory_rotation_;
  }
  void remember_rotation(int degrees){
    if(degrees==rotation())return;
    rotation_=degrees;nvs_handle_t h;if(nvs_open("alcove_design",NVS_READWRITE,&h)!=ESP_OK)return;
    if(nvs_set_u8(h,"rotation",uint8_t(degrees/90))==ESP_OK)nvs_commit(h);nvs_close(h);
  }
  std::string load(){auto v=ignored?std::string():read("layout_v1");if(!v.empty())good_hash=fingerprint(v);return v;}
  std::string read(const char *key){
    nvs_handle_t h;if(nvs_open("alcove_design",NVS_READONLY,&h)!=ESP_OK)return {};
    size_t n=0;auto e=nvs_get_blob(h,key,nullptr,&n);
    if(e!=ESP_OK||!n||n>65536){nvs_close(h);return {};}
    std::string v(n,'\0');e=nvs_get_blob(h,key,&v[0],&n);nvs_close(h);return e==ESP_OK?std::move(v):std::string();
  }
  bool save(const std::string &v){
    if(recovery||v.empty()||v.size()>65536)return false;
    if(restoring)return true;
    auto hash=fingerprint(v);if(hash==good_hash)return true;if(hash==blocked_hash)return false;
    if(trial&&hash==trial_hash)return true;
    nvs_handle_t h;if(nvs_open("alcove_design",NVS_READWRITE,&h)!=ESP_OK)return false;
    auto e=nvs_set_blob(h,"trial_v1",v.data(),v.size());
    if(e==ESP_OK)e=nvs_commit(h);nvs_close(h);
    if(e!=ESP_OK)return false;trial=true;trial_started=0;trial_hash=hash;return true;
  }
  void rendered(uint32_t now){if(trial&&!trial_started)trial_started=now?now:1;}
  bool healthy(uint32_t now,const std::string &v){
    if(recovery||storage_error||uint32_t(now-boot_started)<30000||
       (trial&&uint32_t(now-trial_started)<30000))return false;
    if(!failures&&!trial)return true;
    nvs_handle_t h;if(nvs_open("alcove_design",NVS_READWRITE,&h)!=ESP_OK)return false;
    int e=ESP_OK;
    if(trial){e=nvs_set_blob(h,"layout_v1",v.data(),v.size());if(e==ESP_OK)e=nvs_set_u8(h,"ignore_v1",0);if(e==ESP_OK)nvs_erase_key(h,"trial_v1");}
    if(e==ESP_OK)e=nvs_set_u8(h,"boot_fail",0);
    if(e==ESP_OK)e=nvs_commit(h);nvs_close(h);
    if(e!=ESP_OK)return false;failures=0;if(trial)good_hash=fingerprint(v);trial=false;return true;
  }
  // retry=false boots a clean display without deleting the failed layout.
  // Wi-Fi and owner namespaces are never opened here.
  bool leave(bool retry){
    nvs_handle_t h;if(nvs_open("alcove_design",NVS_READWRITE,&h)!=ESP_OK)return false;
    auto e=nvs_set_u8(h,"ignore_v1",retry?0:1);
    if(e==ESP_OK)e=nvs_set_u8(h,"boot_fail",0);
    if(e==ESP_OK)e=nvs_set_u8(h,"recovery",0);
    if(e==ESP_OK)nvs_erase_key(h,"trial_v1");
    if(e==ESP_OK)e=nvs_commit(h);nvs_close(h);return e==ESP_OK;
  }
};
}
