#pragma once
#include "lvgl.h"
#include <initializer_list>
#include <map>
#include <string>
#include <utility>
#include <algorithm>
#include <cmath>
#include <cstdint>
namespace alcove_display {
inline void light_surface(lv_obj_t *o,bool slider=false){
 for(int selector:{int(LV_PART_MAIN),int(LV_PART_MAIN|LV_STATE_FOCUSED),int(LV_PART_MAIN|LV_STATE_FOCUS_KEY),int(LV_PART_MAIN|LV_STATE_PRESSED),int(LV_PART_MAIN|LV_STATE_DISABLED)}){lv_obj_set_style_border_width(o,0,selector);lv_obj_set_style_outline_width(o,0,selector);lv_obj_set_style_shadow_width(o,0,selector);}
 if(slider)for(int part:{int(LV_PART_INDICATOR),int(LV_PART_KNOB)}){lv_obj_set_style_border_width(o,0,part);lv_obj_set_style_outline_width(o,0,part);lv_obj_set_style_shadow_width(o,0,part);}
}
// Fills a light's slider with its own colour, keeping the theme colour when the
// light's colour would disappear into the card (white light on a pale card).
inline float light_luminance(uint32_t c){
 auto linear=[](float v){return v<=0.04045f?v/12.92f:powf((v+0.055f)/1.055f,2.4f);};
 return 0.2126f*linear(((c>>16)&255)/255.0f)+0.7152f*linear(((c>>8)&255)/255.0f)+0.0722f*linear((c&255)/255.0f);
}
inline void light_fill(uint32_t light,uint32_t surface,uint32_t *color,uint32_t *ink){
 float a=light_luminance(light),b=light_luminance(surface);
 if((std::max(a,b)+0.05f)/(std::min(a,b)+0.05f)<1.25f)return;
 *color=light;
 *ink=(a+0.05f)/0.05f>=1.05f/(a+0.05f)?0x14110D:0xFFFFFF;
}
// The level a finger just chose. Lights report their way there one at a time, so until
// Home Assistant has confirmed it, the slider shows the choice and not those reports.
class LightHold {
 public:
  static LightHold &instance(){static LightHold one;return one;}
  void set(const std::string &slot,int value,uint32_t now){holds_[slot]={value,now};}
  // True while the level is held. A frame sent before the command arrived can't say it is pending, hence the short minimum.
  bool get(const std::string &slot,bool pending,uint32_t now,int *value){
   auto at=holds_.find(slot);if(at==holds_.end())return false;
   uint32_t age=now-at->second.second;
   if(age>20000||(age>1500&&!pending)){holds_.erase(at);return false;}
   *value=at->second.first;return true;}
 private:
  std::map<std::string,std::pair<int,uint32_t>> holds_;
};
}
