#pragma once
// Album artwork for the Music page: one 120x120 RGB565 image, keyed "module/speaker",
// assembled in order from bounded chunks into a back buffer and swapped in when complete,
// so the image on screen never tears while the next one arrives.
#include <cstdint>
#include <cstdlib>
#include <string>
#include <utility>
#include "esp_heap_caps.h"
#include "lvgl.h"
#include <src/misc/cache/instance/lv_image_cache.h>

namespace alcove_display {

class Artwork {
 public:
  static constexpr int SIZE = 120, BYTES = SIZE * SIZE * 2;
  static Artwork &instance() { static Artwork artwork; return artwork; }

  // Returns true when the visible image changed (completed or cleared).
  bool append(const std::string &key, int offset, int total, const std::string &hex) {
    if (key.empty() || key.size() > 80) return false;
    if (total == 0) {
      if (key != key_) return false;
      ready_ = false; key_.clear(); return true;
    }
    if (total != BYTES || offset < 0 || hex.size() % 2 || offset + int(hex.size() / 2) > BYTES) return false;
    if (!allocate()) return false;
    if (offset == 0) { pending_ = key; received_ = 0; }
    if (key != pending_ || offset != received_) return false;
    for (size_t i = 0; i < hex.size(); i += 2) {
      int hi = nibble(hex[i]), lo = nibble(hex[i + 1]);
      if (hi < 0 || lo < 0) { received_ = -1; return false; }
      back_[offset + i / 2] = uint8_t(hi << 4 | lo);
    }
    received_ += hex.size() / 2;
    if (received_ != BYTES) return false;
    std::swap(front_, back_);
    key_ = pending_; ready_ = true; received_ = -1;
    descriptor_.header.magic = LV_IMAGE_HEADER_MAGIC;
    descriptor_.header.cf = LV_COLOR_FORMAT_RGB565;
    descriptor_.header.w = SIZE; descriptor_.header.h = SIZE; descriptor_.header.stride = SIZE * 2;
    descriptor_.data_size = BYTES; descriptor_.data = front_;
    lv_image_cache_drop(&descriptor_);
    return true;
  }

  bool shows(const std::string &key) const { return ready_ && key == key_; }
  const lv_image_dsc_t *image() const { return &descriptor_; }

 private:
  static int nibble(char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    return -1;
  }
  bool allocate() {
    for (uint8_t **buffer : {&front_, &back_}) {
      if (*buffer) continue;
      *buffer = static_cast<uint8_t *>(heap_caps_malloc(BYTES, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT));
      if (!*buffer) *buffer = static_cast<uint8_t *>(malloc(BYTES));
      if (!*buffer) return false;
    }
    return true;
  }
  uint8_t *front_ = nullptr, *back_ = nullptr;
  std::string key_, pending_;
  int received_ = -1;
  bool ready_ = false;
  lv_image_dsc_t descriptor_ = {};
};

}  // namespace alcove_display
