"""Square control pages fit the display; only device/room lists may scroll."""


def augment(c,Lambda):
    def walk(items):
        for item in items:
            kind,node=next(iter(item.items()))
            yield kind,node
            yield from walk(node.get('widgets',[]))
    nodes={n['id']:n for _,n in walk(c['lvgl']['widgets']) if 'id' in n}
    def update(value):
        if isinstance(value,dict):
            for key,item in value.items():
                if isinstance(item,Lambda):
                    source=str(item)
                    # Cycle all assigned thermostats, including other rooms.
                    for delta in (-1,1):
                        old=f'int at=std::find(members.begin(),members.end(),current)-members.begin();id(climate_index)=members[(at+{delta}+members.size())%members.size()];'
                        source=source.replace(old,f'id(climate_index)=(current+{delta}+count)%count;')
                    value[key]=Lambda(source)
                else:update(item)
        elif isinstance(value,list):
            for item in value:update(item)
    update(c['script'])
    code=r'''
if(id(active_module).empty())return;
auto hidden=[](lv_obj_t *o){return lv_obj_has_flag(o,LV_OBJ_FLAG_HIDDEN);};
auto hide=[](lv_obj_t *o,bool yes){if(yes)lv_obj_add_flag(o,LV_OBJ_FLAG_HIDDEN);else lv_obj_clear_flag(o,LV_OBJ_FLAG_HIDDEN);};
auto rect=[](lv_obj_t *o,int x,int y,int w,int h){lv_obj_set_pos(o,x,y);lv_obj_set_size(o,w,h);};
std::string kind;int devices=0;
json::parse_json(id(saved_design),[&](JsonObject d)->bool{for(JsonObject m:d["modules"].as<JsonArray>())if(m["id"].as<std::string>()==id(active_module)){kind=m["type"].as<std::string>();devices=m["devices"].size();}return true;});
// Same title bar as portrait: module title first, the display's room beneath it, and a small clock beside the gear.
lv_color_t quiet=lv_obj_get_style_text_color(id(design_date),LV_PART_MAIN);
rect(id(module_detail_title),20,14,272,40);lv_obj_set_style_text_font(id(module_detail_title),id(design_font_26)->get_lv_font(),0);lv_label_set_long_mode(id(module_detail_title),LV_LABEL_LONG_DOT);
rect(id(design_room),20,54,272,28);lv_obj_set_style_text_font(id(design_room),id(design_font_18)->get_lv_font(),0);lv_label_set_long_mode(id(design_room),LV_LABEL_LONG_DOT);lv_obj_set_style_text_color(id(design_room),quiet,0);
rect(id(design_clock),296,24,92,30);lv_obj_set_style_text_font(id(design_clock),id(design_font_22)->get_lv_font(),0);lv_obj_set_style_text_align(id(design_clock),LV_TEXT_ALIGN_RIGHT,0);lv_obj_set_style_text_color(id(design_clock),quiet,0);hide(id(design_clock),false);
rect(id(control_status),164,396,136,64);lv_obj_set_style_text_font(id(control_status),id(design_font_16)->get_lv_font(),0);
for(auto *o:{id(lighting_list),id(climate_controls_layer),id(climate_options_layer),id(extra_layer)}){
 rect(o,20,92,440,288);lv_obj_clear_flag(o,LV_OBJ_FLAG_SCROLLABLE);
}
lv_obj_add_flag(id(lighting_list),LV_OBJ_FLAG_SCROLLABLE);
if(kind=="climate"){
 hide(id(climate_room),true);hide(id(room_previous),true);hide(id(room_next),true);
 for(auto *o:{id(climate_tab_0),id(climate_tab_1),id(climate_tab_2),id(climate_tab_3)})hide(o,true);
 for(auto *o:{id(device_previous),id(device_next)}){hide(o,devices<2);if(devices>1)lv_obj_clear_state(o,LV_STATE_DISABLED);}
 hide(id(climate_device),false);
}
if(!hidden(id(extra_layer))){
 bool list=!hidden(id(extra_item_0));
 if(list){lv_obj_add_flag(id(extra_layer),LV_OBJ_FLAG_SCROLLABLE);}
 else{
  if(!hidden(id(extra_title)))lv_label_set_text(id(module_detail_title),lv_label_get_text(id(extra_title)));
  hide(id(extra_title),true);
  rect(id(extra_value),0,0,440,52);lv_obj_set_style_text_font(id(extra_value),kind=="timer"?id(design_font_42)->get_lv_font():id(design_font_22)->get_lv_font(),0);lv_label_set_long_mode(id(extra_value),LV_LABEL_LONG_DOT);
  rect(id(extra_secondary),0,56,440,24);lv_label_set_long_mode(id(extra_secondary),LV_LABEL_LONG_DOT);
  lv_obj_t *actions[]={id(extra_button_0),id(extra_button_1),id(extra_button_2)};
  for(int i=0;i<3;i++)rect(actions[i],i*150,80,140,64);
  rect(id(extra_slider_label),0,160,80,48);lv_obj_set_style_text_font(id(extra_slider_label),id(design_font_16)->get_lv_font(),0);
  rect(id(extra_slider),120,176,296,16);lv_obj_set_ext_click_area(id(extra_slider),24);
  for(auto *o:{id(extra_button_3),id(extra_button_4)}){lv_obj_set_y(o,224);lv_obj_set_height(o,64);}
  {
   bool controls=false;for(auto *o:actions)controls|=!hidden(o);
   controls|=!hidden(id(extra_slider));controls|=!hidden(id(extra_button_3));controls|=!hidden(id(extra_button_4));
   if(controls){if(*lv_label_get_text(id(extra_note)))lv_label_set_text(id(control_status),lv_label_get_text(id(extra_note)));hide(id(extra_note),true);}
   else{rect(id(extra_note),0,100,440,180);lv_label_set_long_mode(id(extra_note),LV_LABEL_LONG_WRAP);}
  }
 }
}
'''
    next(s for s in c['script'] if s['id']=='render_design')['then'].append({'lambda':Lambda(code)})
