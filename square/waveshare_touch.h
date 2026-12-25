#pragma once
// Waveshare ESP32-S3-Touch-LCD-4: the touch chip (GT911) is reset through the board's I/O expander
// (CH32V003). A reset that arrives within moments of a message to the expander can leave the
// expander confused until power is removed (usually): the touch chip's interrupt line then floats
// high, every touch reset brings the chip up at the wrong address with an empty configuration, and
// it senses nothing. Over I2C the expander cannot be reliably brought back (tried 2026-11-06), so
// start-up checks the touch chip and, if it never comes up properly, tells the owner to unplug.
#include "esphome/components/i2c/i2c_bus.h"
#include "lvgl.h"
#include "esp_system.h"
#include "esp_rom_sys.h"
namespace alcove_ws4 {

// True when the touch chip answers at its expected address with a real configuration.
inline bool touch_ready(esphome::i2c::I2CBus *bus) {
  const uint8_t reg[2] = {0x80, 0x47};
  uint8_t c[5] = {};
  if (bus->write_readv(0x5D, reg, 2, c, sizeof(c)) != esphome::i2c::ERROR_OK) return false;
  int x = c[1] | c[2] << 8, y = c[3] | c[4] << 8;
  return c[0] != 0 && x > 0 && y > 0;
}

// A restart within moments of a message to the expander can confuse it (a software restart straight
// after a backlight change did, 1 in 5, on 2026-11-06). Every software restart -- wireless update,
// Restart display, recovery -- passes through esp_restart(), which runs this first.
inline void quiet_before_restart() { esp_rom_delay_us(100000); }
inline void protect_restarts() {
  static bool done = false;
  if (!done) done = esp_register_shutdown_handler(quiet_before_restart) == ESP_OK;
}

class TouchWarning {
 public:
  static TouchWarning &instance() { static TouchWarning one; return one; }
  void show(int height, const lv_font_t *font) {
    if (overlay_) return;
    overlay_ = lv_obj_create(lv_layer_top());
    lv_obj_remove_style_all(overlay_);
    lv_obj_set_size(overlay_, 480, height);
    lv_obj_set_style_bg_color(overlay_, lv_color_hex(0x19272C), 0);
    lv_obj_set_style_bg_opa(overlay_, LV_OPA_COVER, 0);
    lv_obj_clear_flag(overlay_, LV_OBJ_FLAG_SCROLLABLE);
    auto *label = lv_label_create(overlay_);
    lv_obj_set_width(label, 416);
    lv_label_set_long_mode(label, LV_LABEL_LONG_WRAP);
    lv_obj_set_style_text_font(label, font, 0);
    lv_obj_set_style_text_color(label, lv_color_hex(0xF2F3E8), 0);
    lv_label_set_text(label, "Touch isn't responding.\n\nUnplug the display for 10 seconds, then plug it back in.");
    lv_obj_center(label);
  }
  // Any touch that does arrive proves touch works, so the warning goes away.
  void hide() {
    if (!overlay_) return;
    lv_obj_delete(overlay_);
    overlay_ = nullptr;
  }
  bool visible() const { return overlay_ != nullptr; }

 private:
  lv_obj_t *overlay_{nullptr};
};

}  // namespace alcove_ws4
