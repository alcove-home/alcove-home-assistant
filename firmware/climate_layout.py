"""The thermostat page: dial, modes and what is left, fitted to the height the display has."""


def augment(c, Lambda, square):
    code = r'''
if(id(active_module).empty())return;
auto rect=[](lv_obj_t *o,int x,int y,int w,int h){lv_obj_set_pos(o,x,y);lv_obj_set_size(o,w,h);};
auto hide_=[](lv_obj_t *o,bool yes){if(yes)lv_obj_add_flag(o,LV_OBJ_FLAG_HIDDEN);else lv_obj_clear_flag(o,LV_OBJ_FLAG_HIDDEN);};
auto hidden_=[](lv_obj_t *o){return lv_obj_has_flag(o,LV_OBJ_FLAG_HIDDEN);};
const bool square=SQUARE;const int H=square?340:650;
const bool tabs=!square&&!hidden_(id(climate_tab_0));
lv_obj_t *row[]={id(climate_fan_direct),id(climate_preset_direct),id(climate_modes_next),id(climate_options)};
if(!hidden_(id(climate_humidity))){hide_(id(climate_options),false);lv_label_set_text(id(climate_options_label),"Humidity");}else hide_(id(climate_options),true);
int shown=0;for(auto *o:row)if(!hidden_(o))shown++;
lv_obj_t *modes[]={id(climate_mode_0),id(climate_mode_1),id(climate_mode_2),id(climate_mode_3)};
int visible=0;for(auto *o:modes)if(!hidden_(o))visible++;
const int below=(visible?76:0)+(shown?(visible?72:76):0),name_h=square?28:0;
const int size=square?std::min(240,H-below-name_h):380,used=(tabs?72:0)+name_h+size+below,dial=(tabs?72:0)+name_h+std::max(0,(H-used)/2),middle=dial+size/2;
for(auto *o:{id(thermostat_arc),id(climate_range_arc)}){rect(o,(440-size)/2,dial,size,size);const int arc=square?12:20;lv_obj_set_style_arc_width(o,arc,LV_PART_MAIN);lv_obj_set_style_arc_width(o,arc,LV_PART_INDICATOR);if(square){lv_obj_set_style_pad_all(o,0,LV_PART_MAIN|LV_STATE_DEFAULT);lv_obj_set_style_pad_all(o,0,LV_PART_MAIN|LV_STATE_DISABLED);}}
if(square){
 const int inner=size-36;rect(id(current_temperature_arc),(440-inner)/2,dial+18,inner,inner);
 rect(id(thermostat_caption),145,middle-58,150,22);rect(id(thermostat_current),145,middle-36,150,46);rect(id(thermostat_action),145,middle+10,150,22);
 for(auto *o:{id(thermostat_caption),id(thermostat_action)})lv_obj_set_style_text_font(o,id(design_font_16)->get_lv_font(),0);
 rect(id(climate_target),135,dial+size-52,170,64);lv_obj_set_width(id(climate_target_label),154);
 rect(id(climate_device),72,0,296,28);lv_obj_set_style_text_font(id(climate_device),id(design_font_18)->get_lv_font(),0);lv_obj_set_style_text_align(id(climate_device),LV_TEXT_ALIGN_CENTER,0);
 rect(id(device_previous),0,0,64,64);rect(id(device_next),376,0,64,64);
 rect(id(climate_options_back),0,0,440,64);rect(id(climate_humidity),0,76,440,44);rect(id(humidity_minus),0,132,64,64);rect(id(humidity_plus),376,132,64,64);
}else{
 rect(id(thermostat_caption),100,middle-86,240,28);rect(id(thermostat_current),100,middle-58,240,110);rect(id(thermostat_action),100,middle+54,240,28);
 for(auto *o:{id(thermostat_caption),id(thermostat_action)})lv_obj_set_style_text_font(o,id(design_font_18)->get_lv_font(),0);
 rect(id(climate_target),124,dial+size-64,192,64);
 if(!tabs)rect(id(climate_device),0,std::max(0,dial-44),440,32);
}
rect(id(climate_minus),0,dial+size-72,72,72);rect(id(climate_plus),368,dial+size-72,72,72);
for(auto *o:{id(climate_minus),id(climate_plus)}){lv_obj_set_style_radius(o,36,0);lv_obj_set_style_text_font(lv_obj_get_child(o,0),id(design_font_34)->get_lv_font(),0);}
{const int w=(440-8*(std::max(visible,1)-1))/std::max(visible,1);int at=0;for(auto *o:modes)if(!hidden_(o)){rect(o,at*(w+8),dial+size+12,w,64);at++;}}
for(auto *o:{id(climate_fan),id(climate_preset)})hide_(o,true);
if(shown){const int w=(440-(shown-1)*8)/shown;int at=0;for(auto *o:row)if(!hidden_(o)){rect(o,at*(w+8),dial+size+(visible?84:12),w,64);at++;}}
'''.replace('SQUARE', 'true' if square else 'false')
    next(s for s in c['script'] if s['id'] == 'render_design')['then'].append({'lambda': Lambda(code)})
