#pragma once
#include "lvgl.h"
#include <algorithm>
#include <map>
#include <string>
namespace alcove_display {
class ScrollMemory {
 public:
  static ScrollMemory &instance(){static ScrollMemory value;return value;}
  void before(lv_obj_t *o,const std::string &key){if(lv_obj_is_visible(o))positions_[key]=std::max(0,int(lv_obj_get_scroll_y(o)));}
  void after(lv_obj_t *o,const std::string &key){if(!lv_obj_is_visible(o))return;lv_obj_update_layout(o);auto p=positions_.find(key);if(p!=positions_.end())lv_obj_scroll_to_y(o,p->second,LV_ANIM_OFF);}
 private:std::map<std::string,int> positions_;
};
}
