#pragma once
// ESPHome needs one compiled Wi-Fi network, and it only processes scan results (which on-screen
// setup lists) while one is configured. The compiled placeholder's name and password are in every
// published firmware image, so anyone could host it and an unconfigured display would join. Before
// Wi-Fi starts, this swaps it for a name and password made fresh from the hardware random number
// generator at every start and never stored, so no one can host a network the display will join.
// A network the owner saves on screen replaces it as before (NetworkRadio::initialize/connect).
#include "esphome/core/component.h"
#include "esphome/components/wifi/wifi_component.h"
#include "esp_random.h"
#include <string>
namespace alcove_setup {

inline std::string random_text(size_t length) {
  static const char alphabet[] = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789";
  std::string out(length, 'x');
  for (auto &c : out) c = alphabet[esp_random() % (sizeof(alphabet) - 1)];
  return out;
}

// Called by AlcoveWifiLock::setup(), just before the Wi-Fi component starts.
inline void lock_unconfigured_wifi() {
  auto *wifi = esphome::wifi::global_wifi_component;
  if (wifi == nullptr) return;
  esphome::wifi::WiFiAP ap;
  ap.set_ssid(random_text(32));
  std::string password = random_text(63);
  ap.set_password(password);
  wifi->set_sta(ap);
  volatile char *p = &password[0];
  for (size_t i = 0; i < password.size(); ++i) p[i] = 0;
}

// Runs just before the Wi-Fi component starts, so the published placeholder is never tried.
class AlcoveWifiLock : public esphome::Component {
 public:
  float get_setup_priority() const override { return esphome::setup_priority::WIFI + 1.0f; }
  void setup() override { lock_unconfigured_wifi(); }
};

}  // namespace alcove_setup
