"""The existing home-controller card transition, with a guarded input shield."""
from copy import deepcopy


# True when this tile is one switch that can toggle right now; the command has gone by then.
TILE_TOGGLE = '''if(id(control_waiting)||id(saved_context).empty()||uint32_t(millis()-id(context_received))>=30000)return false;
std::string module,target;alcove_display::DesignCache::instance().parse(id(saved_design),[&](JsonObject d)->bool{int position=0;for(JsonObject m:d["modules"].as<JsonArray>())if(m["enabled"].as<bool>()){if(position==POSITION&&m["type"].as<std::string>()=="switches"&&m["items"].size()==1){module=m["id"].as<std::string>();target=m["items"][0]["id"].as<std::string>();}position++;}return true;});
if(module.empty())return false;bool usable=false;
json::parse_json(id(saved_context),[&](JsonObject ctx)->bool{for(JsonObject m:ctx["controls"].as<JsonArray>())if(m["id"].as<std::string>()==module)for(JsonObject t:m["targets"].as<JsonArray>())if(t["id"].as<std::string>()==target&&t["available"].as<bool>())for(JsonVariant v:t["commands"].as<JsonArray>())if(v.as<std::string>()=="toggle")usable=true;return true;});
if(!usable)return false;
id(active_module)=module;id(control_action)="toggle";id(control_value)="";id(control_target)=target;id(send_module_command).execute();id(active_module).clear();return true;'''


def augment(c, Lambda, profile=None):
    # Existing generators omit this argument and retain identical portrait output.
    height = profile.height if profile is not None else 800
    width = profile.width if profile is not None else 480
    c['globals'] += [
        {'id':'motion_busy','type':'bool','initial_value':'false'},
        {'id':'motion_enabled','type':'bool','initial_value':'true','restore_value':True},
    ]
    ids = {'design_home','design_back','design_settings','room_previous','room_next',
           'device_previous','device_next','climate_options','climate_options_back'}
    ids.update('module_tile_'+str(i) for i in range(12))
    ids.update('extra_item_'+str(i) for i in range(4))
    actions = []
    def walk(widgets):
        for item in widgets:
            node = next(iter(item.values()))
            if node.get('id','').startswith('extra_button_') and 'on_click' in node:
                i=node['id'].rsplit('_',1)[1];original=deepcopy(node['on_click']);actions.append(original)
                node['on_click']=[{'if':{'condition':{'lambda':Lambda(f'return id(extra_action_{i})=="options"||id(extra_action_{i})=="groups";')},'then':[{'script.execute':{'id':'navigate_design','target':len(actions)-1}}],'else':original}}]
            elif node.get('id') in ids:
                actions.append(deepcopy(node['on_click']))
                node['on_click'] = [{'script.execute':{'id':'navigate_design','target':len(actions)-1}}]
                if node['id'].startswith('module_tile_'):
                    node['on_click'] = [{'if':{'condition':{'lambda':Lambda(TILE_TOGGLE.replace('POSITION',node['id'].rsplit('_',1)[1]))},'else':node['on_click']}}]
            walk(node.get('widgets', []))
    walk(c['lvgl']['widgets'])
    # Edge swipes reuse the exact same navigation/animation path as the buttons.
    from pathlib import Path
    c['esphome']['includes'].append(str(Path(__file__).with_name('edge_swipe.h')))
    if profile is not None:
        c['esphome']['on_boot']['then'].insert(0, {'lambda':Lambda(f'alcove_display::EdgeSwipe::instance().configure_height({height});')})
    settings_target=len(actions);actions.append([{'lambda':Lambda('id(active_module)="settings";')},{'script.execute':'render_design'}])
    home_target=len(actions);actions.append([{'lambda':Lambda('id(active_module).clear();')},{'script.execute':'render_design'}])
    allowed='!id(motion_busy)&&!id(idle_latched)&&!id(saved_design).empty()&&!alcove_setup::UI::instance().visible'
    touch=c['touchscreen'][0]
    touch['on_touch']=[{'lambda':Lambda('alcove_display::EdgeSwipe::instance().begin(touch.x,touch.y,millis(),'+allowed+',touches.size());')}]
    touch['on_update']=[{'lambda':Lambda('if(touches.size()!=1){alcove_display::EdgeSwipe::instance().update(0,0,0);return;}const auto &point=touches[0];alcove_display::EdgeSwipe::instance().update(point.x,point.y,1);')}]
    touch['on_release']=[{'lambda':Lambda('auto gesture=alcove_display::EdgeSwipe::instance().finish(millis(),'+allowed+');if(gesture==alcove_display::EdgeSwipe::SETTINGS&&id(active_module)!="settings")id(navigate_design).execute('+str(settings_target)+');else if(gesture==alcove_display::EdgeSwipe::HOME&&!id(active_module).empty())id(navigate_design).execute('+str(home_target)+');')}]
    # Reserve only the unused 20px edges; a swipe cannot begin on a slider/button.
    for name,y in [('top',0),('bottom',height-20)]:
        c['lvgl']['widgets'].append({'obj':{'id':'edge_'+name,'x':0,'y':y,'width':width,'height':20,'bg_opa':'TRANSP','border_width':0,'pad_all':0,'clickable':True,'scrollable':False}})
    c['lvgl']['widgets'].append({'button':{'id':'motion_setting','x':20,'y':400,'width':440,'height':64,'hidden':True,'on_click':[{'lambda':Lambda('id(motion_enabled)=!id(motion_enabled);')},{'script.execute':'render_design'}],'widgets':[{'label':{'id':'motion_setting_label','text':'Animations: On','align':'CENTER'}}]}})
    render=next(script for script in c['script'] if script['id']=='render_design')
    render['then'].append({'lambda':Lambda('bool settings=id(active_module)=="settings";if(settings)lv_obj_clear_flag(id(motion_setting),LV_OBJ_FLAG_HIDDEN);else lv_obj_add_flag(id(motion_setting),LV_OBJ_FLAG_HIDDEN);lv_label_set_text(id(motion_setting_label),id(motion_enabled)?"Animations: On":"Animations: Off");')})
    roots = ['home_modules','reading_cell_0','reading_cell_1','reading_cell_2','reading_cell_3',
             'motion_setting','module_detail_title','module_detail_value','settings_note','bed_card','hall_card',
             'scenes_layer','climate_controls_layer','climate_options_layer','extra_layer']
    objects = ','.join('id('+name+')' for name in roots)
    animate = '''uint32_t index=0;auto animate=[&](lv_obj_t *w){
if(lv_obj_has_flag(w,LV_OBJ_FLAG_HIDDEN))return;
lv_anim_delete(w,nullptr);lv_obj_set_style_translate_x(w,entering?500:0,0);
lv_anim_t a;lv_anim_init(&a);lv_anim_set_var(&a,w);lv_anim_set_values(&a,entering?500:0,entering?0:-500);
lv_anim_set_duration(&a,entering?260:180);lv_anim_set_delay(&a,std::min<uint32_t>(index++,6)*15);
lv_anim_set_path_cb(&a,lv_anim_path_ease_out);lv_anim_set_exec_cb(&a,[](void *o,int32_t v){lv_obj_set_style_translate_x(static_cast<lv_obj_t*>(o),v,0);});lv_anim_start(&a);};
for(auto *w:{OBJECTS}){if(lv_obj_has_flag(w,LV_OBJ_FLAG_HIDDEN))continue;
if(w==id(home_modules)){for(uint32_t i=0;i<lv_obj_get_child_count(w);i++)animate(lv_obj_get_child(w,i));}else animate(w);}'''.replace('OBJECTS', objects)
    reset = '''for(auto *w:{OBJECTS}){lv_anim_delete(w,nullptr);lv_obj_set_style_translate_x(w,0,0);if(w==id(home_modules))for(uint32_t i=0;i<lv_obj_get_child_count(w);i++){auto *child=lv_obj_get_child(w,i);lv_anim_delete(child,nullptr);lv_obj_set_style_translate_x(child,0,0);}}'''.replace('OBJECTS', objects)
    c['lvgl']['widgets'].append({'obj':{'id':'motion_shield','x':0,'y':0,'width':width,'height':height,'bg_opa':'TRANSP','border_width':0,'hidden':True,'clickable':True,'scrollable':False}})
    c['script'].append({'id':'animate_design','parameters':{'entering':'bool'},'then':[{'lambda':Lambda(animate)}]})
    steps = [{'lambda':Lambda('id(motion_busy)=true;lv_obj_clear_flag(id(motion_shield),LV_OBJ_FLAG_HIDDEN);lv_obj_move_foreground(id(motion_shield));')},
             {'if':{'condition':{'lambda':Lambda('return id(motion_enabled);')},'then':[{'script.execute':{'id':'animate_design','entering':False}},{'delay':'270ms'}]}},
             {'lambda':Lambda(reset)}]
    for i, action in enumerate(actions):
        steps.append({'if':{'condition':{'lambda':Lambda(f'return target=={i};')},'then':action}})
    steps += [{'if':{'condition':{'lambda':Lambda('return id(motion_enabled);')},'then':[{'script.execute':{'id':'animate_design','entering':True}},{'delay':'350ms'}]}},
              {'lambda':Lambda(reset+'lv_obj_add_flag(id(motion_shield),LV_OBJ_FLAG_HIDDEN);id(motion_busy)=false;lv_obj_invalidate(lv_screen_active());')}]
    c['script'].append({'id':'navigate_design','mode':'single','parameters':{'target':'int'},'then':[{'if':{'condition':{'lambda':Lambda('return !id(motion_busy);')},'then':steps}}]})
