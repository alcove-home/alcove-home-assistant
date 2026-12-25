#pragma once
#include "lvgl.h"

// Letter rows use the full width; mode switches and editing controls sit below.
static inline void alcove_network_keyboard_layout(lv_obj_t *keyboard) {
  static const char *const lower[]={"q","w","e","r","t","y","u","i","o","p","\n",
    "a","s","d","f","g","h","j","k","l",LV_SYMBOL_BACKSPACE,"\n",
    "ABC","z","x","c","v","b","n","m",LV_SYMBOL_NEW_LINE,"\n",
    "1#","_","-",".",LV_SYMBOL_LEFT," ",LV_SYMBOL_RIGHT,",",":",LV_SYMBOL_OK,""};
  static const char *const upper[]={"Q","W","E","R","T","Y","U","I","O","P","\n",
    "A","S","D","F","G","H","J","K","L",LV_SYMBOL_BACKSPACE,"\n",
    "abc","Z","X","C","V","B","N","M",LV_SYMBOL_NEW_LINE,"\n",
    "1#","_","-",".",LV_SYMBOL_LEFT," ",LV_SYMBOL_RIGHT,",",":",LV_SYMBOL_OK,""};
  static const lv_buttonmatrix_ctrl_t widths[]={
    (lv_buttonmatrix_ctrl_t)6,(lv_buttonmatrix_ctrl_t)6,(lv_buttonmatrix_ctrl_t)6,(lv_buttonmatrix_ctrl_t)6,(lv_buttonmatrix_ctrl_t)6,(lv_buttonmatrix_ctrl_t)6,(lv_buttonmatrix_ctrl_t)6,(lv_buttonmatrix_ctrl_t)6,(lv_buttonmatrix_ctrl_t)6,(lv_buttonmatrix_ctrl_t)6,
    (lv_buttonmatrix_ctrl_t)6,(lv_buttonmatrix_ctrl_t)6,(lv_buttonmatrix_ctrl_t)6,(lv_buttonmatrix_ctrl_t)6,(lv_buttonmatrix_ctrl_t)6,(lv_buttonmatrix_ctrl_t)6,(lv_buttonmatrix_ctrl_t)6,(lv_buttonmatrix_ctrl_t)6,(lv_buttonmatrix_ctrl_t)6,(lv_buttonmatrix_ctrl_t)3,
    (lv_buttonmatrix_ctrl_t)12,(lv_buttonmatrix_ctrl_t)6,(lv_buttonmatrix_ctrl_t)6,(lv_buttonmatrix_ctrl_t)6,(lv_buttonmatrix_ctrl_t)6,(lv_buttonmatrix_ctrl_t)6,(lv_buttonmatrix_ctrl_t)6,(lv_buttonmatrix_ctrl_t)6,(lv_buttonmatrix_ctrl_t)6,
    (lv_buttonmatrix_ctrl_t)8,(lv_buttonmatrix_ctrl_t)3,(lv_buttonmatrix_ctrl_t)3,(lv_buttonmatrix_ctrl_t)3,(lv_buttonmatrix_ctrl_t)3,(lv_buttonmatrix_ctrl_t)12,(lv_buttonmatrix_ctrl_t)3,(lv_buttonmatrix_ctrl_t)3,(lv_buttonmatrix_ctrl_t)3,(lv_buttonmatrix_ctrl_t)11};
  static const char *const symbols[]={"1","2","3","4","5","6","7","8","9","0","\n",
    "+","&","/","*","=","%","!","?","#","<",">","\n",
    "\\","@","$","(",")","{","}","[","]",";","\"","'","\n",
    "abc","^","~","`",LV_SYMBOL_BACKSPACE,LV_SYMBOL_LEFT," ",LV_SYMBOL_RIGHT,LV_SYMBOL_NEW_LINE,LV_SYMBOL_OK,""};
  static const lv_buttonmatrix_ctrl_t symbol_widths[]={
    (lv_buttonmatrix_ctrl_t)4,(lv_buttonmatrix_ctrl_t)4,(lv_buttonmatrix_ctrl_t)4,(lv_buttonmatrix_ctrl_t)4,(lv_buttonmatrix_ctrl_t)4,(lv_buttonmatrix_ctrl_t)4,(lv_buttonmatrix_ctrl_t)4,(lv_buttonmatrix_ctrl_t)4,(lv_buttonmatrix_ctrl_t)4,(lv_buttonmatrix_ctrl_t)4,
    (lv_buttonmatrix_ctrl_t)4,(lv_buttonmatrix_ctrl_t)4,(lv_buttonmatrix_ctrl_t)4,(lv_buttonmatrix_ctrl_t)4,(lv_buttonmatrix_ctrl_t)4,(lv_buttonmatrix_ctrl_t)4,(lv_buttonmatrix_ctrl_t)4,(lv_buttonmatrix_ctrl_t)4,(lv_buttonmatrix_ctrl_t)4,(lv_buttonmatrix_ctrl_t)4,(lv_buttonmatrix_ctrl_t)4,
    (lv_buttonmatrix_ctrl_t)4,(lv_buttonmatrix_ctrl_t)4,(lv_buttonmatrix_ctrl_t)4,(lv_buttonmatrix_ctrl_t)4,(lv_buttonmatrix_ctrl_t)4,(lv_buttonmatrix_ctrl_t)4,(lv_buttonmatrix_ctrl_t)4,(lv_buttonmatrix_ctrl_t)4,(lv_buttonmatrix_ctrl_t)4,(lv_buttonmatrix_ctrl_t)4,(lv_buttonmatrix_ctrl_t)4,(lv_buttonmatrix_ctrl_t)4,
    (lv_buttonmatrix_ctrl_t)8,(lv_buttonmatrix_ctrl_t)3,(lv_buttonmatrix_ctrl_t)3,(lv_buttonmatrix_ctrl_t)3,(lv_buttonmatrix_ctrl_t)3,(lv_buttonmatrix_ctrl_t)3,(lv_buttonmatrix_ctrl_t)12,(lv_buttonmatrix_ctrl_t)3,(lv_buttonmatrix_ctrl_t)8,(lv_buttonmatrix_ctrl_t)12};
  lv_keyboard_set_map(keyboard,LV_KEYBOARD_MODE_SPECIAL,symbols,symbol_widths);
  lv_keyboard_set_map(keyboard,LV_KEYBOARD_MODE_TEXT_LOWER,lower,widths);
  lv_keyboard_set_map(keyboard,LV_KEYBOARD_MODE_TEXT_UPPER,upper,widths);
  lv_obj_align(keyboard,LV_ALIGN_TOP_LEFT,2,322);
  lv_obj_set_size(keyboard,476,236);
  lv_obj_set_style_pad_all(keyboard,0,LV_PART_MAIN);
  lv_obj_set_style_pad_column(keyboard,1,LV_PART_MAIN);
  lv_obj_set_style_pad_row(keyboard,2,LV_PART_MAIN);
  lv_obj_set_style_border_width(keyboard,0,LV_PART_MAIN);
}

// A centered, single-line caption inside the compact password toggle.
static inline void alcove_network_password_toggle_layout(lv_obj_t *button,const lv_font_t *font) {
  lv_obj_t *label=lv_obj_get_child(button,0);
  lv_obj_set_size(button,96,64);
  lv_obj_set_width(label,80);
  lv_obj_set_style_text_font(label,font,0);
  lv_label_set_long_mode(label,LV_LABEL_LONG_CLIP);
  lv_obj_center(label);
}

// Enter advances past a manually entered SSID; it submits only the password.
static inline bool alcove_network_keyboard_ready(lv_event_t *e,lv_obj_t *keyboard,
                                                 lv_obj_t *ssid,lv_obj_t *password) {
  if(lv_event_get_target(e)==ssid) {
    lv_keyboard_set_textarea(keyboard,password);
    lv_obj_remove_state(ssid,LV_STATE_FOCUSED);
    lv_obj_add_state(password,LV_STATE_FOCUSED);
    return false;
  }
  return lv_event_get_target(e)==password;
}
