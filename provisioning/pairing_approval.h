#pragma once
#include "lvgl.h"

// Top-layer ownership decision: an opaque full-screen input shield and centered card.
static inline lv_obj_t *alcove_pairing_approval(lv_obj_t *parent,int height,
    const lv_font_t *body,const lv_font_t *small,const lv_font_t *hero,
    lv_color_t background,lv_color_t surface,lv_color_t ink,lv_color_t accent,lv_color_t accent_ink,
    const char *code,lv_event_cb_t decision,void *approve_data) {
  auto *overlay=lv_obj_create(parent);lv_obj_remove_style_all(overlay);
  lv_obj_set_pos(overlay,0,0);lv_obj_set_size(overlay,480,height);
  lv_obj_set_style_bg_color(overlay,background,0);lv_obj_set_style_bg_opa(overlay,LV_OPA_COVER,0);
  lv_obj_clear_flag(overlay,LV_OBJ_FLAG_SCROLLABLE);lv_obj_add_flag(overlay,LV_OBJ_FLAG_CLICKABLE);
  lv_obj_clear_flag(overlay,LV_OBJ_FLAG_EVENT_BUBBLE);lv_obj_clear_flag(overlay,LV_OBJ_FLAG_GESTURE_BUBBLE);
  auto *card=lv_obj_create(overlay);lv_obj_remove_style_all(card);lv_obj_set_size(card,440,304);lv_obj_center(card);
  lv_obj_set_style_radius(card,16,0);lv_obj_set_style_bg_color(card,surface,0);lv_obj_set_style_bg_opa(card,LV_OPA_COVER,0);lv_obj_clear_flag(card,LV_OBJ_FLAG_SCROLLABLE);
  auto label=[&](const char *text,int y,int h,const lv_font_t *font){auto *o=lv_label_create(card);lv_obj_set_pos(o,24,y);lv_obj_set_size(o,392,h);lv_obj_set_style_text_font(o,font,0);lv_obj_set_style_text_color(o,ink,0);lv_obj_set_style_text_align(o,LV_TEXT_ALIGN_CENTER,0);lv_label_set_long_mode(o,LV_LABEL_LONG_WRAP);lv_label_set_text(o,text);};
  label("Connect Home Assistant?",20,36,body);
  label("Approve to connect this display.\nCheck the matching code first.",64,54,small);
  label(code,132,64,hero);
  for(int i=0;i<2;i++){
    auto *button=lv_button_create(card);lv_obj_remove_style_all(button);lv_obj_set_pos(button,24+i*202,220);lv_obj_set_size(button,190,64);
    lv_obj_set_style_radius(button,16,0);lv_obj_set_style_bg_opa(button,LV_OPA_COVER,0);lv_obj_set_style_bg_color(button,i?accent:background,0);
    auto *text=lv_label_create(button);lv_label_set_text(text,i?"Approve":"Decline");lv_obj_set_style_text_font(text,body,0);lv_obj_set_style_text_color(text,i?accent_ink:ink,0);lv_obj_center(text);
    lv_obj_add_event_cb(button,decision,LV_EVENT_CLICKED,i?approve_data:nullptr);
  }
  lv_obj_move_foreground(overlay);return overlay;
}
