"""Interactive top-edge settings shade, independent of the underlying module."""
def augment(c,Lambda,spec,profile=None):
    height=profile.height if profile is not None else 800
    compact=height<800
    globals_=[('drawer_visible','bool','false'),('drawer_tracking','bool','false'),('drawer_return_home','bool','false')]
    c['globals'] += [{'id':n,'type':t,'initial_value':v} for n,t,v in globals_]
    children=[{'label':{'id':'drawer_heading','text':'Settings','x':20,'y':24 if compact else 72,'width':440,'height':60,'text_font':'design_font_34'}}]
    controls=[]
    for name,y in [('local_settings',0 if compact else 160),('motion_setting',216 if compact else 600)]:
        node=next(w for w in c['lvgl']['widgets'] if next(iter(w.values())).get('id')==name)
        c['lvgl']['widgets'].remove(node);next(iter(node.values()))['y']=y
        if compact:
            obj=next(iter(node.values()))
            if name=='motion_setting':
                obj.update(x=320,width=140,height=64)
                for child in obj.get('widgets',[]):child['label']['text_font']='design_font_18'
            else:
                obj['height']=280
                for child in obj.get('widgets',[]):
                    widget=next(iter(child.values()));identity=widget.get('id','')
                    if identity=='settings_brightness':widget.update(x=144,y=24,width=272)
                    elif identity=='brightness_value':widget.update(x=0,y=30,width=120,height=28,text_align='LEFT')
                    elif identity.startswith('settings_') and identity not in ('settings_network','settings_about'):widget.update(y=124,height=64)
                    elif identity in ('settings_network','settings_about'):
                        widget.update(x=0 if identity=='settings_network' else 150,y=216,width=140,height=64)
                        for child in widget.get('widgets',[]):child['label'].update(text='Wi-Fi' if identity=='settings_network' else 'About',text_font='design_font_18')
                    elif widget.get('text')=='Brightness':widget.update(x=0,y=0,width=128,height=28,text_font='design_font_18')
                    elif widget.get('text')=='Appearance':widget.update(y=88,height=28,text_font='design_font_18')
                    else:widget['hidden']=True
        (controls if compact else children).append(node)
    if compact:
        children.append({'obj':{'id':'drawer_controls','x':0,'y':96,'width':480,'height':284,'pad_all':0,'border_width':0,'radius':0,'bg_opa':'TRANSP','scrollable':False,'scrollbar_mode':'OFF','scroll_chain_ver':False,'scroll_chain_hor':False,'widgets':controls}})
    children += [{'button':{'id':'drawer_done','x':20,'y':700,'width':440,'height':64,'border_width':0,'radius':16,'on_click':[{'script.execute':{'id':'settle_settings_drawer','opened':False}}],'widgets':[{'label':{'text':'Done','align':'CENTER','text_font':'design_font_22'}}]}}, {'obj':{'id':'drawer_handle','x':204,'y':782,'width':72,'height':5,'radius':3,'border_width':0,'clickable':False}}]
    if compact:
        children[-2]['button']['y']=profile.footer.y
        children[-1]['obj']['y']=height-18
    c['lvgl']['widgets'].append({'obj':{'id':'settings_drawer','x':0,'y':-height,'width':480,'height':height,'pad_all':0,'border_width':0,'radius':0,'bg_opa':'COVER','hidden':True,'scrollable':False,'widgets':children}})
    # Existing settings styling is reused while the underlying page stays active.
    for script in c['script']:
        if script['id']!='render_design':continue
        for step in script['then']:
            if 'lambda' not in step:continue
            text=str(step['lambda']).replace('bool settings=id(active_module)=="settings";', 'bool settings=id(drawer_visible)||id(active_module)=="settings";')
            text=text.replace('if(id(active_module)!="settings"){lv_obj_add_flag(id(local_settings)', 'if(!id(drawer_visible)&&id(active_module)!="settings"){lv_obj_add_flag(id(local_settings)')
            step['lambda']=Lambda(text)
    render='if(!id(drawer_visible))return;json::parse_json(id(saved_design),[&](JsonObject d)->bool{std::string mode=id(local_mode).empty()?d["mode"].as<std::string>():id(local_mode);uint32_t bg=0,fg=0,surface=0;'
    for palette,themes in spec['themes'].items():
        for mode,t in themes.items():
            render+=f'if(d["palette"].as<std::string>()=="{palette}"&&mode=="{mode}"){{bg=0x{t["background"][1:]};fg=0x{t["text"][1:]};surface=0x{t["card"][1:]};}}'
    render+='lv_obj_set_style_bg_color(id(settings_drawer),lv_color_hex(bg),0);lv_obj_set_style_text_color(id(settings_drawer),lv_color_hex(fg),0);lv_obj_set_style_bg_color(id(drawer_done),lv_color_hex(surface),0);lv_obj_set_style_text_color(id(drawer_done),lv_color_hex(fg),0);lv_obj_set_style_bg_color(id(drawer_handle),lv_color_hex(fg),0);lv_obj_set_ext_click_area(id(settings_brightness),16);return true;});'
    if compact:render=render.replace('lv_obj_set_ext_click_area(id(settings_brightness),16)', 'lv_obj_set_ext_click_area(id(settings_brightness),24)')
    next(s for s in c['script'] if s['id']=='render_design')['then'].append({'lambda':Lambda(render)})
    c['script'].append({'id':'settle_settings_drawer','mode':'restart','parameters':{'opened':'bool'},'then':[
        {'lambda':Lambda('''id(drawer_tracking)=false;id(drawer_visible)=true;id(motion_busy)=true;lv_obj_clear_flag(id(settings_drawer),LV_OBJ_FLAG_HIDDEN);lv_obj_move_foreground(id(settings_drawer));lv_obj_clear_flag(id(motion_shield),LV_OBJ_FLAG_HIDDEN);lv_obj_move_foreground(id(motion_shield));id(render_design).execute();lv_anim_delete(id(settings_drawer),nullptr);lv_anim_t a;lv_anim_init(&a);lv_anim_set_var(&a,id(settings_drawer));lv_anim_set_values(&a,lv_obj_get_y(id(settings_drawer)),opened?0:-800);lv_anim_set_duration(&a,id(motion_enabled)?220:1);lv_anim_set_path_cb(&a,lv_anim_path_ease_out);lv_anim_set_exec_cb(&a,[](void *o,int32_t y){lv_obj_set_y(static_cast<lv_obj_t*>(o),y);});lv_anim_start(&a);''')},
        {'delay':'230ms'},
        {'lambda':Lambda('''lv_anim_delete(id(settings_drawer),nullptr);lv_obj_set_y(id(settings_drawer),opened?0:-800);id(drawer_visible)=opened;if(!opened)lv_obj_add_flag(id(settings_drawer),LV_OBJ_FLAG_HIDDEN);if(id(drawer_return_home)){id(active_module).clear();id(drawer_return_home)=false;}id(motion_busy)=false;lv_obj_add_flag(id(motion_shield),LV_OBJ_FLAG_HIDDEN);id(render_design).execute();lv_obj_invalidate(lv_screen_active());''')}
    ]})
    gear=next(w['button'] for w in c['lvgl']['widgets'] if w.get('button',{}).get('id')=='design_settings')
    gear['on_click']=[{'script.execute':{'id':'settle_settings_drawer','opened':True}}]
    touch=c['touchscreen'][0]
    begin='''id(drawer_tracking)=alcove_display::EdgeSwipe::instance().display_y(touch.x,touch.y)<20&&!id(drawer_visible)&&!id(motion_busy)&&!id(idle_latched)&&!id(saved_design).empty()&&!alcove_setup::UI::instance().visible&&touches.size()==1;'''
    touch['on_touch'].append({'lambda':Lambda(begin)})
    # Always cancel a multi-touch update, then retract at release.
    update='''if(!id(drawer_tracking))return;int distance=alcove_display::EdgeSwipe::instance().pull_distance();if(distance>0){bool first=!id(drawer_visible);id(drawer_visible)=true;lv_obj_clear_flag(id(settings_drawer),LV_OBJ_FLAG_HIDDEN);if(first){lv_obj_move_foreground(id(settings_drawer));id(render_design).execute();}lv_obj_set_y(id(settings_drawer),-800+distance);}else if(id(drawer_visible))lv_obj_set_y(id(settings_drawer),-800);'''
    touch['on_update'].append({'lambda':Lambda(update)})
    old=str(touch['on_release'][0]['lambda'])
    start=old.index('if(gesture==alcove_display::EdgeSwipe::SETTINGS')
    home=old[old.index('else if(gesture==alcove_display::EdgeSwipe::HOME',start):].replace('else if','if',1)
    touch['on_release']=[{'lambda':Lambda(old[:start]+'''if(id(drawer_tracking)){id(drawer_tracking)=false;if(id(drawer_visible))id(settle_settings_drawer).execute(gesture==alcove_display::EdgeSwipe::SETTINGS);return;}if(gesture==alcove_display::EdgeSwipe::HOME&&id(drawer_visible)){id(drawer_return_home)=true;id(settle_settings_drawer).execute(false);return;}'''+home)}]
    if height!=800:
        for script in c['script']:
            if script['id']=='settle_settings_drawer':
                for step in script['then']:
                    if 'lambda' in step:step['lambda']=Lambda(str(step['lambda']).replace('-800',str(-height)))
        for step in touch['on_update']:
            if 'lambda' in step:step['lambda']=Lambda(str(step['lambda']).replace('-800',str(-height)))
