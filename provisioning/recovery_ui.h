#pragma once
#include "esphome.h"
#include "design_store.h"
#include "on_device_ui.h"
#include "esp_system.h"
namespace alcove_setup {
// Uses only compiled fonts and plain LVGL controls; never parses a design/logo.
class RecoveryUI {
 public:
  lv_obj_t *overlay=nullptr,*note=nullptr;const lv_font_t *font=nullptr;
  static RecoveryUI &instance(){static RecoveryUI r;return r;}
  void label(const char *text,int y,int height){auto *l=lv_label_create(overlay);lv_obj_set_pos(l,32,y);lv_obj_set_size(l,416,height);lv_label_set_text(l,text);lv_obj_set_style_text_font(l,font,0);lv_obj_set_style_text_color(l,lv_color_hex(0xF2F3E8),0);}
  void button(const char *text,int y,int code){
    auto *b=lv_button_create(overlay);lv_obj_set_pos(b,32,y);lv_obj_set_size(b,416,64);lv_obj_set_style_radius(b,16,0);lv_obj_set_style_bg_color(b,lv_color_hex(code==0?0xA8BFB1:0x283B41),0);
    auto *l=lv_label_create(b);lv_label_set_text(l,text);lv_obj_set_style_text_font(l,font,0);lv_obj_set_style_text_color(l,lv_color_hex(code==0?0x19272C:0xF2F3E8),0);lv_obj_center(l);
    lv_obj_add_event_cb(b,[](lv_event_t *e){auto &r=instance();int code=int(reinterpret_cast<intptr_t>(lv_event_get_user_data(e)));
      if(code==2){lv_obj_add_flag(r.overlay,LV_OBJ_FLAG_HIDDEN);UI::instance().open_network(false);return;}
      if(alcove_display::DesignStore::instance().leave(code==1)){esp_restart();}
      else if(r.note)lv_label_set_text(r.note,"Could not save. Please try again.");
    },LV_EVENT_CLICKED,reinterpret_cast<void*>(intptr_t(code)));
  }
  void show(int height,const lv_font_t *f){
    font=f;overlay=lv_obj_create(lv_layer_top());lv_obj_remove_style_all(overlay);lv_obj_set_size(overlay,480,height);lv_obj_set_pos(overlay,0,0);lv_obj_set_style_bg_color(overlay,lv_color_hex(0x19272C),0);lv_obj_set_style_bg_opa(overlay,LV_OPA_COVER,0);lv_obj_add_flag(overlay,LV_OBJ_FLAG_CLICKABLE);lv_obj_clear_flag(overlay,LV_OBJ_FLAG_SCROLLABLE);
    int top=(height-432)/2;label("Display recovery",top+8,38);label("Your Wi-Fi and pairing are safe.\nChoose how to restart the display.",top+60,76);
    button("Start with a clean display",top+156,0);button("Restore last working layout",top+232,1);button("Wi-Fi settings",top+308,2);
    note=lv_label_create(overlay);lv_obj_set_pos(note,32,top+386);lv_obj_set_size(note,416,42);lv_obj_set_style_text_font(note,f,0);lv_obj_set_style_text_color(note,lv_color_hex(0xF2F3E8),0);lv_label_set_text(note,"Recovery does not erase your setup.");
  }
  void tick(){if(!overlay)return;if(!UI::instance().visible){lv_obj_clear_flag(overlay,LV_OBJ_FLAG_HIDDEN);lv_obj_move_foreground(overlay);}}
};
}
