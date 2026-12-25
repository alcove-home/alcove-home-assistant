"""Open scene choices inside their room, retaining stable scene command IDs."""
def augment(c,Lambda):
 def walk(items):
  for item in items:
   n=next(iter(item.values()));yield n;yield from walk(n.get('widgets',[]))
 nodes={n['id']:n for n in walk(c['lvgl']['widgets']) if 'id' in n}
 c['globals'] += [{'id':'lighting_scene_room','type':'std::string','initial_value':'""'},{'id':'light_press_x','type':'int','initial_value':'0'},{'id':'light_press_y','type':'int','initial_value':'0'},{'id':'light_press_value','type':'int','initial_value':'0'},{'id':'light_press_at','type':'uint32_t','initial_value':'0'}]
 names=['bed','hall']+['light_row_'+str(i) for i in range(2,24)]
 for name in names:
  for suffix in ('title','ink_title','state','ink_state'):nodes[name+'_'+suffix]['width']=328
  events=[{'lambda':Lambda('id(lighting_scene_room)=id('+name+'_slot);lv_obj_scroll_to_y(id(lighting_list),0,LV_ANIM_OFF);')},{'script.execute':'render_design'}]
  # A tap on the slider opens the room when it has scenes; a drag still dims, and the fill and words follow the finger.
  slider=nodes[name+'_slider'];release=slider['on_release']
  release[0]['if']['then'].append({'lambda':Lambda('alcove_display::LightHold::instance().set(id('+name+'_slot),lv_slider_get_value(id('+name+'_slider)),millis());')})
  slider['on_press']=[{'lambda':Lambda('lv_point_t at;lv_indev_get_point(lv_indev_active(),&at);id(light_press_x)=at.x;id(light_press_y)=at.y;id(light_press_at)=millis();id(light_press_value)=lv_slider_get_value(id('+name+'_slider));')}]
  slider['on_value']=[{'lambda':Lambda('if(!lv_obj_has_state(id('+name+'_slider),LV_STATE_PRESSED))return;lv_obj_set_width(id('+name+'_ink_clip),440*int(x)/100);std::string words=int(x)?str_sprintf("On · %d%%",int(x)):std::string("Off");lv_label_set_text(id('+name+'_state),words.c_str());lv_label_set_text(id('+name+'_ink_state),words.c_str());')}]
  slider['on_release']=[{'if':{'condition':{'lambda':Lambda('lv_point_t at;lv_indev_get_point(lv_indev_active(),&at);return !lv_indev_get_scroll_obj(lv_indev_active())&&id('+name+'_opens)&&abs(at.x-id(light_press_x))<16&&abs(at.y-id(light_press_y))<16&&uint32_t(millis()-id(light_press_at))<600;')},'then':[{'lambda':Lambda('lv_slider_set_value(id('+name+'_slider),id(light_press_value),LV_ANIM_OFF);')}]+events,'else':release}}]
  c['globals'].append({'id':name+'_opens','type':'bool','initial_value':'false'})
  nodes[name+'_card']['widgets'].append({'button':{'id':name+'_scenes','x':0,'y':0,'width':352,'height':88,'pad_all':0,'border_width':0,'shadow_width':0,'outline_width':0,'bg_opa':'TRANSP','radius':0,'hidden':True,'on_click':events}})
 code=r'''
auto hide=[](lv_obj_t *o,bool yes){if(yes)lv_obj_add_flag(o,LV_OBJ_FLAG_HIDDEN);else lv_obj_clear_flag(o,LV_OBJ_FLAG_HIDDEN);};
lv_obj_t *cards[]={CARDS};lv_obj_t *links[]={LINKS};std::string *slots[]={SLOTS};lv_obj_t *scenes[]={SCENES};lv_obj_t *sliders[]={SLIDERS};lv_obj_t *states[]={STATES};lv_obj_t *ink_states[]={INK_STATES};bool *opens[]={OPENS};
for(auto *open:opens)*open=false;
for(auto *link:links)alcove_display::light_surface(link);
if(id(active_module)!=id(light_module)){id(lighting_scene_room).clear();return;}
json::parse_json(id(saved_design),[&](JsonObject d)->bool{for(JsonObject m:d["modules"].as<JsonArray>())if(m["id"].as<std::string>()==id(active_module)&&m["type"].as<std::string>()=="lighting"){
 auto items=m["scenes"].as<JsonArray>();auto room=[&](JsonObject scene)->std::string{if(scene["room"].is<const char *>())return scene["room"].as<std::string>();return m["slots"][0].as<std::string>();};
 bool has_rooms=false;for(JsonObject slot:d["slots"].as<JsonArray>())if(slot["enabled"]==true)for(JsonVariant selected:m["slots"].as<JsonArray>())if(selected.as<std::string>()==slot["id"].as<std::string>())has_rooms=true;bool standalone=!has_rooms;bool inside=!id(lighting_scene_room).empty();for(int i=0;i<24;i++){int has=0;for(JsonObject scene:items)if(room(scene)==*slots[i])has++;
 // A room that can dim opens from a tap on its slider; one that cannot opens from this overlay instead.
 bool dims=!lv_obj_has_flag(sliders[i],LV_OBJ_FLAG_HIDDEN);*opens[i]=has&&!inside&&dims;hide(links[i],inside||!has||dims);
 if(has&&!inside&&!lv_obj_has_flag(cards[i],LV_OBJ_FLAG_HIDDEN)&&!lv_obj_has_state(sliders[i],LV_STATE_PRESSED)){std::string words=std::string(lv_label_get_text(states[i]))+str_sprintf(has==1?" · %d scene":" · %d scenes",has);lv_label_set_text(states[i],words.c_str());lv_label_set_text(ink_states[i],words.c_str());}
 if(inside){hide(cards[i],*slots[i]!=id(lighting_scene_room));if(*slots[i]==id(lighting_scene_room))lv_obj_set_pos(cards[i],0,0);}else{auto ink=lv_obj_get_style_text_color(id(scenes_heading),LV_PART_MAIN);lv_obj_set_style_text_color(links[i],ink,0);}}
 hide(id(scenes_layer),!inside&&!standalone);if(!inside&&!standalone)return true;lv_obj_set_pos(id(scenes_layer),0,standalone?0:100);std::string room_name;for(JsonObject s:d["slots"].as<JsonArray>())if(s["id"].as<std::string>()==id(lighting_scene_room))room_name=s["label"].as<std::string>();if(!room_name.empty())lv_label_set_text(id(module_detail_title),room_name.c_str());lv_label_set_text(id(scenes_heading),"Scenes");lv_obj_t *scene_labels[]={SCENE_LABELS};lv_obj_set_size(id(scenes_heading),440,56);int at=0;for(int i=0;i<24;i++){bool shown=i<int(items.size())&&(standalone||room(items[i].as<JsonObject>())==id(lighting_scene_room));hide(scenes[i],!shown);if(shown){std::string words=items[i]["label"].as<std::string>();if(!room_name.empty()&&words.size()>room_name.size()+1&&words.rfind(room_name+" ",0)==0)words=words.substr(room_name.size()+1);lv_label_set_text(scene_labels[i],words.c_str());lv_obj_set_pos(scenes[i],(at%2)*226,64+(at/2)*76);at++;}}lv_obj_set_height(id(scenes_layer),64+((at+1)/2)*76);
}return true;});
'''
 for token,values in [('CARDS',['id('+n+'_card)' for n in names]),('LINKS',['id('+n+'_scenes)' for n in names]),('SLOTS',['&id('+n+'_slot)' for n in names]),('SCENES',['id(scene_'+str(i)+')' for i in range(24)]),('SCENE_LABELS',['id(scene_'+str(i)+'_label)' for i in range(24)]),('INK_STATES',['id('+n+'_ink_state)' for n in names]),('SLIDERS',['id('+n+'_slider)' for n in names]),('STATES',['id('+n+'_state)' for n in names]),('OPENS',['&id('+n+'_opens)' for n in names])]:code=code.replace(token,','.join(values))
 next(s for s in c['script'] if s['id']=='render_design')['then'].append({'lambda':Lambda(code)})
 # Back exits a room's scene menu before leaving Lighting.
 node=nodes['design_back'];old=node['on_click'];node['on_click']=[{'if':{'condition':{'lambda':Lambda('return !id(lighting_scene_room).empty();')},'then':[{'lambda':Lambda('id(lighting_scene_room).clear();lv_obj_scroll_to_y(id(lighting_list),0,LV_ANIM_OFF);')},{'script.execute':'render_design'}],'else':old}}]
