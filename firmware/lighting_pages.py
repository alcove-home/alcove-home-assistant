"""One scrollable lighting surface with stable, full-size room controls."""
from copy import deepcopy
from pathlib import Path

def augment(c,Lambda,spec):
    c['esphome']['includes'].append(str(Path(__file__).with_name('lighting_cache.h')))
    c['esphome']['includes'].append(str(Path(__file__).with_name('light_surface.h')))
    names=['bed','hall']+['light_row_'+str(i) for i in range(2,24)]
    template=deepcopy(next(w['obj'] for w in c['lvgl']['widgets'] if w.get('obj',{}).get('id')=='bed_card'))
    globals_template=[deepcopy(g) for g in c['globals'] if g['id'] in ('bed_token','bed_received','bed_ready')]
    def rename(value,name):
        if isinstance(value,dict):return {k:rename(v,name) for k,v in value.items()}
        if isinstance(value,list):return [rename(v,name) for v in value]
        if isinstance(value,str):return type(value)(value.replace('bed_',name+'_'))
        return value
    for name in names[2:]:
        c['lvgl']['widgets'].append({'obj':rename(template,name)})
        c['globals'] += rename(globals_template,name)
    c['globals'] += [{'id':name+'_slot','type':'std::string','initial_value':'""'} for name in names]
    c['globals'].append({'id':'light_module','type':'std::string','initial_value':'""'})
    children=[]
    for i,name in enumerate(names):
        node=next(w for w in c['lvgl']['widgets'] if w.get('obj',{}).get('id')==name+'_card')
        c['lvgl']['widgets'].remove(node);node['obj'].update(x=0,y=i*100,hidden=True,scrollable=False)
        def bind(value):
            if isinstance(value,dict):
                for k,v in value.items():
                    if isinstance(v,Lambda):
                        text=str(v).replace('root["slot"]="bed";',f'root["slot"]=id({name}_slot);').replace('root["slot"]="hall";',f'root["slot"]=id({name}_slot);')
                        if text.startswith('return id('):text=text.replace('return ', 'return !lv_indev_get_scroll_obj(lv_indev_active()) && ',1)
                        value[k]=Lambda(text)
                    else:bind(v)
            elif isinstance(value,list):
                for v in value:bind(v)
        bind(node);children.append(node)
    scenes=next(w for w in c['lvgl']['widgets'] if w.get('obj',{}).get('id')=='scenes_layer')
    c['lvgl']['widgets'].remove(scenes);scenes['obj'].update(x=0,y=200);children.append(scenes)
    scene_widgets=scenes['obj']['widgets']
    for i in range(4,24):
        original=deepcopy(next(w for w in scene_widgets if w.get('button',{}).get('id')=='scene_'+str(i%4)))
        def scene_copy(value):
            if isinstance(value,dict):return {k:scene_copy(v) for k,v in value.items()}
            if isinstance(value,list):return [scene_copy(v) for v in value]
            if isinstance(value,str):return type(value)(value.replace('scene_'+str(i%4),'scene_'+str(i)).replace('id(scene_page)*4+'+str(i%4),str(i)))
            return value
        original=scene_copy(original);original['button'].update(x=i%2*226,y=34+i//2*70);scene_widgets.append(original)
    for script in c['script']:
        def expand(value):
            if isinstance(value,dict):
                for k,v in value.items():
                    if isinstance(v,Lambda) and 'auto scenes=selected["scenes"]' in str(v):
                        t=str(v).replace('for(int i=0;i<4;i++){int at=id(scene_page)*4+i','for(int i=0;i<24;i++){int at=i')
                        for suffix in ('','_label'):
                            old=','.join('id(scene_'+str(i)+suffix+')' for i in range(4))
                            new=','.join('id(scene_'+str(i)+suffix+')' for i in range(24));t=t.replace(old,new)
                        t=t.replace('hide(id(scene_next),scenes.size()<=4);','hide(id(scene_next),true);lv_obj_set_height(id(scenes_layer),34+((scenes.size()+1)/2)*70);')
                        value[k]=Lambda(t)
                    else:expand(v)
            elif isinstance(value,list):
                for v in value:expand(v)
        expand(script)
    c['lvgl']['widgets'].append({'obj':{'id':'lighting_list','x':20,'y':282,'width':440,'height':400,'pad_all':0,'border_width':0,'radius':0,'bg_opa':'TRANSP','hidden':True,'scrollbar_mode':'AUTO','scroll_dir':'VER','scroll_chain_ver':False,'scroll_chain_hor':False,'widgets':children}})
    # Animate the viewport once, rather than separately translating its children.
    def animation_walk(value):
        if isinstance(value,dict):
            for k,v in value.items():
                if isinstance(v,Lambda) and 'id(bed_card),id(hall_card),' in v and 'lv_anim_' in v:value[k]=Lambda(str(v).replace('id(bed_card),id(hall_card),','id(lighting_list),').replace('id(scenes_layer),',''))
                else:animation_walk(v)
        elif isinstance(value,list):
            for v in value:animation_walk(v)
    animation_walk(c['script'])
    frame=next(a for a in c['api']['actions'] if a['action']=='controller_frame_v1')
    frame['then']=[{'lambda':Lambda('''if(payload.size()>2048)return;json::parse_json(payload,[&](JsonObject x)->bool{if(x["v"].as<int>()!=1||!x["slot"].is<const char *>()||!x["token"].is<const char *>()||!x["state"].is<const char *>()||!x["label"].is<const char *>())return false;std::string slot=x["slot"].as<std::string>();bool known=false;json::parse_json(id(saved_design),[&](JsonObject d)->bool{for(JsonObject s:d["slots"].as<JsonArray>())if(s["id"].as<std::string>()==slot)known=true;return true;});if(known)alcove_display::LightingCache::instance().put(slot,payload,millis());return known;});''')},{'script.execute':'render_design'}]
    context=next(a for a in c['api']['actions'] if a['action']=='controller_context_v2')
    clock='if(x["clock"].is<const char *>()&&x["clock"].as<std::string>().size()<=16)lv_label_set_text(id(design_clock),x["clock"].as<const char *>());if(x["date"].is<const char *>()&&x["date"].as<std::string>().size()<=48)lv_label_set_text(id(design_date),x["date"].as<const char *>());'
    context['then'][0]['lambda']=Lambda(str(context['then'][0]['lambda']).replace('id(control_token)=x["token"].as<std::string>();','id(control_token)=x["token"].as<std::string>();'+clock))
    render='auto hide=[](lv_obj_t *o,bool h){if(h)lv_obj_add_flag(o,LV_OBJ_FLAG_HIDDEN);else lv_obj_clear_flag(o,LV_OBJ_FLAG_HIDDEN);};auto enable=[](lv_obj_t *o,bool yes){if(yes)lv_obj_clear_state(o,LV_STATE_DISABLED);else lv_obj_add_state(o,LV_STATE_DISABLED);};\n'
    for suffix,typ in [('card','lv_obj_t *'),('slider','lv_obj_t *'),('button','lv_obj_t *'),('title','lv_obj_t *'),('state','lv_obj_t *'),('ink_clip','lv_obj_t *'),('ink_title','lv_obj_t *'),('ink_state','lv_obj_t *'),('power_icon','lv_obj_t *'),('slot','std::string *'),('token','std::string *'),('received','uint32_t *'),('ready','bool *')]:
        render+=typ+' '+suffix+'s[]={'+','.join(('&' if typ in ('std::string *','uint32_t *','bool *') else '')+'id('+name+'_'+suffix+')' for name in names)+'};\n'
    render+='''for(int i=0;i<24;i++){alcove_display::light_surface(cards[i]);alcove_display::light_surface(sliders[i],true);alcove_display::light_surface(ink_clips[i]);alcove_display::light_surface(buttons[i]);lv_obj_clear_flag(ink_clips[i],LV_OBJ_FLAG_SCROLLABLE);}
bool lighting=false;json::parse_json(id(saved_design),[&](JsonObject d)->bool{JsonObject selected;for(JsonObject m:d["modules"].as<JsonArray>())if(m["enabled"].as<bool>()&&m["id"].as<std::string>()==id(active_module)&&m["type"].as<std::string>()=="lighting")selected=m;
lighting=!selected.isNull();if(!lighting)return true;
hide(id(lighting_list),false);lv_obj_set_width(id(module_detail_title),440);
bool changed=id(light_module)!=id(active_module);if(changed){id(light_module)=id(active_module);lv_obj_scroll_to_y(id(lighting_list),0,LV_ANIM_OFF);}
uint32_t fg=0,surface=0,color=0,ink=0;
'''
    for palette,themes in spec['themes'].items():
        for mode,t in themes.items():
            at=spec['control_roles'][palette]['lighting']
            render+=f'if(d["palette"].as<std::string>()=="{palette}"&&d["mode"].as<std::string>()=="{mode}"){{fg=0x{t["text"][1:]};surface=0x{t["card"][1:]};color=0x{t["steps"][at][1:]};ink=0x{t["inks"][at][1:]};}}\n'
    render+='''std::vector<std::string> selected_slots,labels;for(JsonObject s:d["slots"].as<JsonArray>())if(s["enabled"].as<bool>())for(JsonVariant member:selected["slots"].as<JsonArray>())if(member.as<std::string>()==s["id"].as<std::string>()){selected_slots.push_back(s["id"].as<std::string>());labels.push_back(s["label"].as<std::string>());}
for(int i=0;i<24;i++){
 bool present=i<int(selected_slots.size());hide(cards[i],!present);if(!present){*readys[i]=false;slots[i]->clear();tokens[i]->clear();continue;}
 lv_obj_set_pos(cards[i],0,i*100);
 // Preserve the value under a finger; a background frame must not change a drag.
 if(lv_obj_has_state(sliders[i],LV_STATE_PRESSED)||lv_obj_has_state(buttons[i],LV_STATE_PRESSED))continue;
 *slots[i]=selected_slots[i];*readys[i]=false;tokens[i]->clear();std::string label=labels[i],state="Offline";int value=0;bool dimmable=false,pending=false;uint32_t card_color=color,card_ink=ink;
 auto cached=alcove_display::LightingCache::instance().get(*slots[i]);if(cached&&uint32_t(millis()-cached->received)<30000)json::parse_json(cached->payload,[&](JsonObject x)->bool{
 *tokens[i]=x["token"].as<std::string>();*receiveds[i]=cached->received;std::string raw=x["state"].as<std::string>(),status=x["status"].as<std::string>();pending=status=="pending";*readys[i]=(raw=="on"||raw=="off")&&!tokens[i]->empty();dimmable=x["dimmable"].as<bool>();if(raw=="on"&&x["color"].is<uint32_t>())alcove_display::light_fill(x["color"].as<uint32_t>(),surface,&card_color,&card_ink);value=raw=="on"?std::max(0,std::min(100,x["brightness"].as<int>())):0;
 bool held=dimmable&&(raw=="on"||raw=="off")&&alcove_display::LightHold::instance().get(*slots[i],pending,millis(),&value);
 label=x["label"].as<std::string>();state=status=="failed"?"Could not apply":status=="not_confirmed"?"Not confirmed":held?(value?str_sprintf("On · %d%%",value):std::string("Off")):raw=="on"?(dimmable?str_sprintf("On · %d%%",value):"On"):raw=="off"?"Off":"Unavailable";return true;});
 hide(sliders[i],!dimmable);lv_slider_set_value(sliders[i],value,LV_ANIM_OFF);enable(sliders[i],*readys[i]&&dimmable);enable(buttons[i],*readys[i]&&!pending);
 lv_obj_set_style_bg_color(cards[i],lv_color_hex(surface),0);lv_obj_set_style_bg_color(sliders[i],lv_color_hex(surface),0);lv_obj_set_style_bg_color(sliders[i],lv_color_hex(card_color),LV_PART_INDICATOR);
 lv_label_set_text(titles[i],label.c_str());lv_label_set_text(states[i],state.c_str());lv_label_set_text(ink_titles[i],label.c_str());lv_label_set_text(ink_states[i],state.c_str());lv_obj_set_width(ink_clips[i],dimmable?440*value/100:0);
 for(auto *o:{titles[i],states[i]}){lv_obj_set_style_bg_opa(o,LV_OPA_TRANSP,0);lv_obj_set_style_text_color(o,lv_color_hex(fg),0);}for(auto *o:{ink_titles[i],ink_states[i]})lv_obj_set_style_text_color(o,lv_color_hex(card_ink),0);
 lv_obj_set_style_img_recolor_opa(power_icons[i],LV_OPA_COVER,0);lv_obj_set_style_img_recolor(power_icons[i],lv_color_hex(dimmable&&value>=90?card_ink:fg),0);
}
lv_obj_set_pos(id(scenes_layer),0,selected_slots.size()*100);return true;});
if(!lighting){hide(id(lighting_list),true);id(light_module).clear();}
'''
    c['script'].append({'id':'render_lighting_list','then':[{'lambda':Lambda(render)}]})
    next(s for s in c['script'] if s['id']=='render_design')['then'].append({'script.execute':'render_lighting_list'})
