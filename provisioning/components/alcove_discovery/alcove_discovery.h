#pragma once
#include "esphome/core/component.h"
#include "esphome/core/application.h"
#include "esphome/core/helpers.h"
#include <mdns.h>
namespace esphome::alcove_discovery {
class AlcoveDiscovery : public Component {
 public:
  void set_model(const std::string &model){model_=model;}
  float get_setup_priority() const override { return setup_priority::AFTER_CONNECTION; }
  void setup() override {
    if (mdns_init() != ESP_OK) { mark_failed(); return; }
    const auto &name = App.get_name();
    auto mac = get_mac_address();
    if (mdns_hostname_set(name.c_str()) != ESP_OK || mdns_instance_name_set(name.c_str()) != ESP_OK) {
      mdns_free(); mark_failed(); return;
    }
    mdns_txt_item_t txt[] = {{"node", name.c_str()}, {"mac", mac.c_str()},
      {"model", model_.c_str()}, {"protocol", "6"}, {"bootstrap", "srp-code-v2"}};
    if (mdns_service_add(nullptr, "_alcove", "_tcp", 6053, txt, 5) != ESP_OK) {
      mdns_free(); mark_failed();
    }
  }
  void on_shutdown() override { if (!is_failed()) { mdns_free(); delay(40); } }
 protected:
  std::string model_="bedroom_p4";
};
}
