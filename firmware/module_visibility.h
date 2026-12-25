#pragma once
#include "lvgl.h"
#include <cstring>
namespace alcove_display {
inline void module_visibility(const char *kind,bool options,lv_obj_t *climate,lv_obj_t *climate_options,lv_obj_t *extra){
  const bool thermostat=std::strcmp(kind,"climate")==0;
  const bool other=*kind&&std::strcmp(kind,"lighting")!=0&&!thermostat&&std::strcmp(kind,"settings")!=0;
  auto visible=[](lv_obj_t *object,bool show){if(show)lv_obj_clear_flag(object,LV_OBJ_FLAG_HIDDEN);else lv_obj_add_flag(object,LV_OBJ_FLAG_HIDDEN);};
  visible(climate,thermostat&&!options);visible(climate_options,thermostat&&options);visible(extra,other);
}
}
