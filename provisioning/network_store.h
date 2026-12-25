#pragma once
#include <cstdint>
#include <cstring>
#include "nvs.h"

namespace alcove_setup {
// Independent of ESPHome's config/version hash. Never stores ownership/design data.
class NetworkStore {
 public:
  struct Record {uint32_t version=1;char ssid[33]{};char password[65]{};uint8_t hidden=0;uint8_t reserved=0;};
  static bool valid(const Record &r) {
    return r.version==1 && r.ssid[0] && r.ssid[32]=='\0' && r.password[64]=='\0' && r.hidden<=1 && r.reserved==0;
  }
  bool load(Record &record) {
    nvs_handle_t handle;
    if(nvs_open("alcove_net",NVS_READONLY,&handle)!=ESP_OK)return false;
    size_t size=sizeof(record);Record loaded{};
    auto status=nvs_get_blob(handle,"wifi_v1",&loaded,&size);nvs_close(handle);
    if(status!=ESP_OK||size!=sizeof(loaded)||!valid(loaded))return false;
    record=loaded;return true;
  }
  bool save(const Record &record) {
    if(!valid(record))return false;
    nvs_handle_t handle;
    if(nvs_open("alcove_net",NVS_READWRITE,&handle)!=ESP_OK)return false;
    auto status=nvs_set_blob(handle,"wifi_v1",&record,sizeof(record));
    if(status==ESP_OK)status=nvs_commit(handle);
    nvs_close(handle);return status==ESP_OK;
  }
};
} // namespace alcove_setup
