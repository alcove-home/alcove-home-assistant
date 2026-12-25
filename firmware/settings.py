"""Local display settings; HA remains the source of saved layout configuration."""
def augment(c,Lambda,spec):
    c['globals'] += [{'id':'local_mode','type':'std::string','initial_value':'""'}, {'id':'settings_mode','type':'std::string','initial_value':'"light"'}, {'id':'local_brightness','type':'int','initial_value':'100'}, {'id':'active_brightness','type':'int','initial_value':'100'}]
    # Override presentation only; retain the received design and its acknowledged revision.
    for script in c['script']:
        if script['id'] not in ('render_design','render_module_controls','render_extra_modules'):continue
        for step in script['then']:
            if 'lambda' in step:
                step['lambda']=Lambda(str(step['lambda']).replace('d["mode"].as<std::string>()','(id(local_mode).empty()?d["mode"].as<std::string>():id(local_mode))'))
    children=[{'label':{'text':'Brightness','x':0,'y':0,'width':300,'height':30,'text_font':'design_font_22'}}, {'label':{'id':'brightness_value','text':'100%','x':344,'y':0,'width':96,'height':30,'text_align':'RIGHT'}}, {'slider':{'id':'settings_brightness','x':24,'y':58,'width':392,'height':16,'radius':8,'knob':{'width':32,'height':32,'pad_all':0,'border_width':0,'shadow_width':0,'radius':16},'min_value':10,'max_value':100,'value':100,'on_value':[{'lambda':Lambda('id(local_brightness)=int(x);auto call=id(display_backlight).turn_on();call.set_brightness(x/100.0f);call.set_transition_length(0);call.perform();lv_label_set_text(id(brightness_value),str_sprintf("%d%%",int(x)).c_str());')}] }}, {'label':{'text':'Appearance','x':0,'y':118,'width':440,'height':30,'text_font':'design_font_22'}}]
    for i,mode in enumerate(('light','dark','night')):
        code=('if(id(settings_mode)!="night")id(active_brightness)=id(local_brightness);id(local_brightness)=20;' if mode=='night' else 'if(id(settings_mode)=="night")id(local_brightness)=id(active_brightness);')+f'id(local_mode)="{mode}";auto call=id(display_backlight).turn_on();call.set_brightness(id(local_brightness)/100.0f);call.perform();'
        children.append({'button':{'id':'settings_'+mode,'x':i*150,'y':160,'width':140,'height':64,'on_click':[{'lambda':Lambda(code)},{'script.execute':'render_design'}],'widgets':[{'label':{'text':mode.title(),'align':'CENTER','text_align':'CENTER'}}]}})
    children.append({'label':{'text':'Applies to this display until the next design save.','x':0,'y':232,'width':440,'height':44,'text_font':'design_font_16','long_mode':'WRAP'}})
    children.append({'button':{'id':'settings_network','x':0,'y':280,'width':440,'height':64,'on_click':[{'script.execute':'open_network_settings'}],'widgets':[{'label':{'text':'Wi-Fi / Network','align':'CENTER'}}]}})
    children.append({'button':{'id':'settings_about','x':0,'y':360,'width':440,'height':64,'on_click':[{'script.execute':'open_about_settings'}],'widgets':[{'label':{'text':'About this display','align':'CENTER'}}]}})
    c['lvgl']['widgets'].append({'obj':{'id':'local_settings','x':20,'y':300,'width':440,'height':424,'bg_opa':'TRANSP','border_width':0,'pad_all':0,'scrollable':False,'hidden':True,'widgets':children}})
    motion=next(v['button'] for v in c['lvgl']['widgets'] if v.get('button',{}).get('id')=='motion_setting');motion['y']=640;motion['height']=64
    render='''if(id(active_module)!="settings"){lv_obj_add_flag(id(local_settings),LV_OBJ_FLAG_HIDDEN);return;}lv_obj_clear_flag(id(local_settings),LV_OBJ_FLAG_HIDDEN);lv_obj_add_flag(id(settings_note),LV_OBJ_FLAG_HIDDEN);if(id(saved_design).empty())return;json::parse_json(id(saved_design),[&](JsonObject d)->bool{id(settings_mode)=id(local_mode).empty()?d["mode"].as<std::string>():id(local_mode);uint32_t fg=0,bg=0,surface=0,accent=0,ink=0;'''
    for palette,themes in spec['themes'].items():
        for mode,t in themes.items():
            render+=f'if(d["palette"].as<std::string>()=="{palette}"&&id(settings_mode)=="{mode}"){{fg=0x{t["text"][1:]};bg=0x{t["background"][1:]};surface=0x{t["card"][1:]};accent=0x{t["steps"][0][1:]};ink=0x{t["inks"][0][1:]};}}'
    render+='''lv_obj_set_style_text_color(id(local_settings),lv_color_hex(fg),0);lv_obj_set_style_bg_color(id(settings_brightness),lv_color_hex(surface),0);lv_obj_set_style_bg_color(id(settings_brightness),lv_color_hex(accent),LV_PART_INDICATOR);lv_obj_set_style_bg_color(id(settings_brightness),lv_color_hex(fg),LV_PART_KNOB);if(!lv_obj_has_state(id(settings_brightness),LV_STATE_PRESSED))lv_slider_set_value(id(settings_brightness),id(local_brightness),LV_ANIM_OFF);lv_label_set_text(id(brightness_value),str_sprintf("%d%%",id(local_brightness)).c_str());'''
    for mode in ('light','dark','night'):
        render+=f'lv_obj_set_style_bg_color(id(settings_{mode}),lv_color_hex(id(settings_mode)=="{mode}"?accent:surface),0);lv_obj_set_style_text_color(id(settings_{mode}),lv_color_hex(id(settings_mode)=="{mode}"?ink:fg),0);'
    render+='for(auto *o:{id(settings_network),id(settings_about)}){lv_obj_set_style_bg_color(o,lv_color_hex(surface),0);lv_obj_set_style_text_color(o,lv_color_hex(fg),0);}lv_obj_set_style_bg_color(id(motion_setting),lv_color_hex(surface),0);lv_obj_set_style_text_color(id(motion_setting),lv_color_hex(fg),0);return true;});'
    next(s for s in c['script'] if s['id']=='render_design')['then'].append({'lambda':Lambda(render)})
    # A newly saved design supersedes a local appearance override; repeated delivery does not.
    c['globals'].append({'id':'settings_revision','type':'std::string','initial_value':'""'})
    action=next(a for a in c['api']['actions'] if a['action']=='controller_design_v6')
    code=str(action['then'][0]['lambda']);code=code.replace('id(saved_design)=std::move(incoming)', 'if(id(settings_revision)!=revision){if(id(local_mode)=="night"){id(local_brightness)=id(active_brightness);id(idle_level)=-1;}id(local_mode).clear();id(settings_revision)=revision;}id(saved_design)=std::move(incoming)');action['then'][0]['lambda']=Lambda(code)
