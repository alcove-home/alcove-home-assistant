"""Opt-in compact geometry over the shared renderer and command handlers.

The square profile reflows content; it never scales a portrait framebuffer.
Portrait output is deliberately untouched when this augment is not selected.
"""


def augment(c, Lambda, profile):
    if profile.key != 'square':
        raise ValueError('Only the established square profile is supported here')
    def walk(items):
        for item in items:
            kind, node = next(iter(item.items()))
            yield kind, node
            yield from walk(node.get('widgets', []))
    nodes = {node['id']: node for _, node in walk(c['lvgl']['widgets']) if 'id' in node}
    for name in ('design_home', 'design_back'):
        nodes[name]['y'] = profile.footer.y
    nodes['idle_wake_shield']['height'] = profile.height
    for name in ('lighting_list', 'climate_controls_layer', 'climate_options_layer', 'extra_layer'):
        nodes[name].update(y=168, height=188, scroll_dir='VER', scrollbar_mode='ACTIVE',
                           scroll_chain_ver=False, scroll_chain_hor=False)
        nodes[name].pop('scrollable', None)
    nodes['control_status'].update(y=364, height=24)
    nodes['home_modules'].update(y=260, height=120)
    for name in ('extra_slider','thermostat_arc'):
        node=nodes[name]
        node['on_release']=[{'if':{'condition':{'lambda':Lambda('return !lv_indev_get_scroll_obj(lv_indev_active());')},'then':node['on_release']}}]
    for kind, node in walk(c['lvgl']['widgets']):
        if kind == 'button' and node.get('id','').startswith(('climate_', 'humidity_', 'room_', 'device_', 'scene_')):
            # Wider, taller rows are positioned below by the compact renderer.
            node['height'] = max(64, node.get('height', 64))
            node['width'] = max(64, node.get('width', 64))
    # Model/orientation already exist in schema 2. Keep protocol version unchanged.
    def validators(value):
        if isinstance(value, dict):
            for key, item in value.items():
                if isinstance(item, Lambda) and 'd["model"].as<std::string>()' in item:
                    value[key] = Lambda(str(item).replace('!="bedroom_p4"', '!="kitchen_s3"').replace('!="portrait"', '!="square"'))
                else:
                    validators(item)
        elif isinstance(value, list):
            for item in value:
                validators(item)
    validators(c['api'])
    c['globals'] += [{'id':'square_home_scroll','type':'int','initial_value':'0'},
                     {'id':'square_page_key','type':'std::string','initial_value':'""'}]
    render = next(s for s in c['script'] if s['id']=='render_design')
    render['then'].insert(0, {'lambda':Lambda('if(!lv_obj_has_flag(id(home_modules),LV_OBJ_FLAG_HIDDEN))id(square_home_scroll)=lv_obj_get_scroll_y(id(home_modules));')})
    code = r'''
auto hidden=[](lv_obj_t *o){return lv_obj_has_flag(o,LV_OBJ_FLAG_HIDDEN);};
auto hide=[](lv_obj_t *o,bool yes){if(yes)lv_obj_add_flag(o,LV_OBJ_FLAG_HIDDEN);else lv_obj_clear_flag(o,LV_OBJ_FLAG_HIDDEN);};
auto rect=[](lv_obj_t *o,int x,int y,int w,int h){lv_obj_set_pos(o,x,y);lv_obj_set_size(o,w,h);};
bool home=id(active_module).empty();
hide(id(design_clock),!home);hide(id(design_date),!home);
lv_obj_set_style_text_font(id(design_clock),id(design_font_42)->get_lv_font(),0);
rect(id(design_clock),20,14,220,52);rect(id(design_date),20,66,300,24);lv_obj_set_style_text_align(id(design_clock),LV_TEXT_ALIGN_LEFT,0);
rect(id(design_room),20,home?92:20,356,home?32:64);if(home){lv_obj_set_style_text_font(id(design_room),id(design_font_22)->get_lv_font(),0);lv_label_set_long_mode(id(design_room),LV_LABEL_LONG_DOT);}
rect(id(design_settings),396,home?62:20,64,64);
// Home icon sits in the top-right corner above the gear, clear of the readings row at y=128.
if(home){lv_obj_set_y(id(alcove_wordmark),22);lv_obj_set_y(id(alcove_dot),22);lv_obj_set_y(id(design_logo),lv_obj_get_y(id(design_logo))-34);lv_obj_set_y(id(design_initials),6);}
if(!home)for(auto *o:{id(design_logo),id(design_initials),id(alcove_wordmark),id(alcove_dot)})hide(o,true);
rect(id(module_detail_title),20,92,440,64);
lv_obj_set_style_text_font(id(module_detail_title),id(design_font_26)->get_lv_font(),0);
rect(id(module_detail_value),20,168,440,188);rect(id(empty_home),20,176,440,160);
rect(id(design_home),312,396,148,64);rect(id(design_back),20,396,132,64);
rect(id(control_status),20,364,440,24);
for(auto *o:{id(lighting_list),id(climate_controls_layer),id(climate_options_layer),id(extra_layer)}){
 rect(o,20,168,440,188);lv_obj_add_flag(o,LV_OBJ_FLAG_SCROLLABLE);lv_obj_set_scroll_dir(o,LV_DIR_VER);
}
// All room/scene controls retain their full size inside the same lighting list.
for(auto *o:{id(scene_0),id(scene_1),id(scene_2),id(scene_3)})lv_obj_set_height(o,64);
rect(id(scene_next),270,176,170,64);
// A compact viewport scrolls the thermostat, rather than shrinking the dial.
bool multi=!hidden(id(climate_room));
for(auto *o:{id(room_previous),id(room_next)})lv_obj_set_y(o,0);
rect(id(room_previous),0,0,64,64);rect(id(room_next),376,0,64,64);
rect(id(climate_room),72,0,296,64);
rect(id(device_previous),0,multi?76:0,64,64);rect(id(device_next),376,multi?76:0,64,64);
rect(id(climate_device),72,multi?76:0,296,64);
int dial_y=multi?152:76, dial_size=220;


rect(id(thermostat_current),140,dial_y+64,160,60);
rect(id(thermostat_action),140,dial_y+124,160,40);
int control_y=dial_y+dial_size+12;
rect(id(climate_minus),0,control_y,64,64);rect(id(climate_target),76,control_y,288,64);rect(id(climate_plus),376,control_y,64,64);
lv_obj_t *modes[]={id(climate_mode_0),id(climate_mode_1),id(climate_mode_2),id(climate_mode_3)};
for(int i=0;i<4;i++)rect(modes[i],(i%2)*226,control_y+76+(i/2)*76,214,64);
rect(id(climate_modes_next),0,control_y+228,214,64);rect(id(climate_options),226,control_y+228,214,64);
rect(id(climate_options_back),0,0,440,64);rect(id(climate_fan),0,76,440,64);rect(id(climate_preset),0,152,440,64);
rect(id(climate_humidity),0,228,440,44);rect(id(humidity_minus),0,284,64,64);rect(id(humidity_plus),376,284,64,64);
// Shared extra-module controls are packed in semantic rows after state rendering.
// No control is removed; hidden/unsupported controls naturally release space.
std::string key=id(active_module)+":"+id(extra_selected)+":"+std::to_string(id(extra_options));
if(key!=id(square_page_key)){
 lv_obj_scroll_to_y(id(extra_layer),0,LV_ANIM_OFF);
 lv_obj_scroll_to_y(id(climate_controls_layer),0,LV_ANIM_OFF);
 lv_obj_scroll_to_y(id(climate_options_layer),0,LV_ANIM_OFF);id(square_page_key)=key;
}
if(home&&!id(saved_design).empty())json::parse_json(id(saved_design),[&](JsonObject d)->bool{
 const int readings=id(readings_shown);
 for(auto *o:{id(reading_cell_0),id(reading_cell_1),id(reading_cell_2),id(reading_cell_3)})lv_obj_set_y(o,176);
 bool rows=d["layout"].as<std::string>()=="large_buttons";
 int top=readings?200:136;rect(id(home_modules),20,top,440,460-top);rect(id(empty_home),20,top,440,460-top);
 // One quiet readings line (value + label); the polish pass lays out each cell's text.
 for(auto *o:{id(reading_cell_0),id(reading_cell_1),id(reading_cell_2),id(reading_cell_3)}){lv_obj_set_y(o,136);lv_obj_set_height(o,40);}
 if(rows)lv_obj_add_flag(id(home_modules),LV_OBJ_FLAG_SCROLLABLE);else lv_obj_clear_flag(id(home_modules),LV_OBJ_FLAG_SCROLLABLE);
 lv_obj_t *tiles[]={TILES};lv_obj_t *titles[]={TITLES};lv_obj_t *summaries[]={SUMMARIES};lv_obj_t *icons[]={ICONS};
 lv_obj_t *chips[]={CHIPS};lv_obj_t *badges[]={BADGES};
 int count=0;for(auto *o:tiles)if(!hidden(o))count++;
 int tile_h=count>=3?(460-top-12)/2:460-top,y=0;
 for(int i=0;i<count;){int columns=rows||count==1||(count==3&&i==2)?1:2;
  int n=std::min(columns,count-i),w=columns==1?440:213,row_h=rows?88:tile_h;
  for(int j=0;j<n;j++){int k=i+j;
   if(rows){lv_label_set_long_mode(titles[k],LV_LABEL_LONG_WRAP);lv_label_set_long_mode(summaries[k],LV_LABEL_LONG_WRAP);rect(icons[k],20,28,28,28);lv_obj_set_pos(titles[k],72,12);lv_obj_set_width(titles[k],hidden(summaries[k])?348:168);lv_obj_set_style_text_font(titles[k],id(design_font_22)->get_lv_font(),0);lv_obj_set_height(titles[k],LV_SIZE_CONTENT);lv_obj_update_layout(titles[k]);{int title_h=std::min<int>(64,lv_obj_get_height(titles[k]));lv_obj_set_height(titles[k],title_h);lv_obj_set_y(titles[k],(88-title_h)/2);}rect(chips[k],14,20,48,48);lv_obj_set_style_radius(chips[k],24,0);rect(icons[k],24,30,28,28);
    rect(summaries[k],250,30,170,28);lv_label_set_long_mode(summaries[k],LV_LABEL_LONG_DOT);lv_obj_set_style_text_align(summaries[k],LV_TEXT_ALIGN_RIGHT,0);}
   else{
    // Same composition as portrait tiles: state chip and pill on top, label and summary anchored to the bottom.
    bool big=row_h>=150;int chip=big?52:44,pad=big?12:10,inset=pad+(chip-28)/2,summary_h=big?26:20,title_h=big?34:28;
    rect(chips[k],pad,pad,chip,chip);lv_obj_set_style_radius(chips[k],chip/2,0);rect(icons[k],inset,inset,28,28);lv_obj_align(badges[k],LV_ALIGN_TOP_RIGHT,-pad,inset);
    int summary_y=row_h-pad-summary_h,title_bottom=hidden(summaries[k])?row_h-pad:summary_y-2;
    rect(summaries[k],pad+2,summary_y,w-2*pad-4,summary_h);lv_obj_set_style_text_font(summaries[k],big?id(design_font_18)->get_lv_font():id(design_font_16)->get_lv_font(),0);lv_label_set_long_mode(summaries[k],LV_LABEL_LONG_DOT);
    rect(titles[k],pad+2,title_bottom-title_h,w-2*pad-4,title_h);lv_obj_set_style_text_font(titles[k],big?id(design_font_26)->get_lv_font():id(design_font_22)->get_lv_font(),0);lv_label_set_long_mode(titles[k],LV_LABEL_LONG_DOT);
   }
   rect(tiles[k],j*227,y,w,row_h);
  }
  y+=row_h+12;i+=n;
 }
 lv_obj_update_layout(id(home_modules));lv_obj_scroll_to_y(id(home_modules),rows?id(square_home_scroll):0,LV_ANIM_OFF);
 return true;
});
'''
    for token, prefix in [('TILES','module_tile_'),('TITLES','module_title_'),('SUMMARIES','module_summary_'),('ICONS','module_icon_'),('CHIPS','module_chip_'),('BADGES','module_badge_')]:
        code = code.replace(token, ','.join('id('+prefix+str(i)+')' for i in range(12)))
    render['then'].append({'lambda':Lambda(code)})
