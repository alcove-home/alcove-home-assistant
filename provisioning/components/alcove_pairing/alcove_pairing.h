#pragma once
#include "esphome/core/component.h"
#include <esp_http_server.h>
#include <esp_srp.h>
#include <freertos/FreeRTOS.h>
#include <freertos/queue.h>
#include <freertos/semphr.h>
#include <atomic>
#include <mutex>
#include <string>
namespace esphome::alcove_pairing {
class AlcovePairing : public Component {
 public:
  void setup() override;
  void loop() override;
  void on_shutdown() override;
 protected:
  struct Request {std::string body,response;SemaphoreHandle_t done=nullptr;};
  httpd_handle_t server_=nullptr;
  QueueHandle_t queue_=nullptr;
  esp_srp_handle_t *srp_=nullptr;
  std::atomic<bool> stopping_{false};
  std::mutex admission_;
  uint8_t key_[64]{};
  void clear_session_();
  std::string process_(const std::string &body);
  static esp_err_t handle_(httpd_req_t *req);
};
}
