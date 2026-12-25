"""Visual polish pass, applied last on both display profiles (approved 2026-10-31).

- Type: Light tabular numerals for the clock and big values, SemiBold titles.
- Home: one readings line (value then quiet label), quiet idle tiles that fill with
  their module color only while active, and a state pill only for a finished timer.
- Module pages: a title bar with Back, title, "room · time", Home and Settings,
  replacing the footer; secondary buttons are borderless tonal fills and the one
  primary action of a page is filled with the module color.
- Timer countdown ring, album artwork on Music, press feedback, and an ambient clock
  while the screen is dimmed.

Geometry that other renderers own (tile grids, list roots) is only extended, never
reflowed, so their own tests keep describing the layout.
"""


def augment(c, Lambda, spec, profile=None):
    square = profile is not None
    height = profile.height if square else 800

    def walk(items):
        for item in items:
            kind, node = next(iter(item.items()))
            yield kind, node
            yield from walk(node.get('widgets', []))
    nodes = {n['id']: n for _, n in walk(c['lvgl']['widgets']) if 'id' in n}

    nodes['extra_layer']['widgets'].insert(0, {'arc': {
        'id': 'timer_ring', 'x': 110, 'y': 0, 'width': 220, 'height': 220, 'hidden': True,
        'clickable': False, 'adjustable': False, 'min_value': 0, 'max_value': 1000, 'value': 1000,
        'start_angle': 0, 'end_angle': 360, 'rotation': 270, 'mode': 'NORMAL'}})

    # Album artwork arrives from Home Assistant in chunks (custom_components/.../artwork.py).
    from pathlib import Path
    c['esphome']['includes'].append(str(Path(__file__).with_name('artwork.h')))
    nodes['extra_layer']['widgets'].append({'image': {'id': 'music_artwork', 'src': 'icon_music_2', 'x': 0, 'y': 0, 'hidden': True}})
    c['api']['actions'].append({'action': 'controller_artwork_v1', 'variables': {'payload': 'string'}, 'then': [{'lambda': Lambda(
        'if(payload.size()>6400)return;bool changed=false;'
        'json::parse_json(payload,[&](JsonObject x)->bool{if(!x["key"].is<const char *>()||!x["offset"].is<int>()||!x["total"].is<int>()||!x["data"].is<const char *>())return false;'
        'changed=alcove_display::Artwork::instance().append(x["key"].as<std::string>(),x["offset"].as<int>(),x["total"].as<int>(),x["data"].as<std::string>());return true;});'
        'if(changed)id(render_design).execute();')}]})

    # Ambient clock: shown under the wake shield while the idle policy has dimmed the screen.
    clock_y, date_y = (96, 232) if square else (236, 376)
    ambient = {'obj': {'id': 'ambient_layer', 'x': 0, 'y': 0, 'width': 480, 'height': height, 'hidden': True,
                       'clickable': False, 'scrollable': False, 'border_width': 0, 'radius': 0, 'pad_all': 0, 'bg_opa': 'COVER',
                       'widgets': [
                           {'label': {'id': 'ambient_clock', 'text': '', 'x': 20, 'y': clock_y, 'width': 440, 'text_align': 'CENTER', 'text_font': 'design_light_96'}},
                           {'label': {'id': 'ambient_date', 'text': '', 'x': 20, 'y': date_y, 'width': 440, 'text_align': 'CENTER', 'text_font': 'design_font_22', 'long_mode': 'DOT'}},
                           {'label': {'id': 'ambient_detail', 'text': '', 'x': 20, 'y': date_y + 36, 'width': 440, 'text_align': 'CENTER', 'text_font': 'design_font_22', 'long_mode': 'DOT'}}]}}
    at = next(i for i, w in enumerate(c['lvgl']['widgets']) if next(iter(w.values())).get('id') == 'idle_wake_shield')
    c['lvgl']['widgets'].insert(at, ambient)
    shield = nodes['idle_wake_shield']
    shield['on_click'][0]['lambda'] = Lambda(str(shield['on_click'][0]['lambda']) + 'lv_obj_add_flag(id(ambient_layer),LV_OBJ_FLAG_HIDDEN);')

    themes = ''
    for pi, (palette, modes) in enumerate(spec['themes'].items()):
        themes += ('if' if pi == 0 else 'else if') + f'(palette=="{palette}"){{\n'
        for mi, (mode, t) in enumerate(modes.items()):
            themes += ('if' if mi == 0 else 'else if') + f'(mode=="{mode}"){{bg=0x{t["background"][1:]};fg=0x{t["text"][1:]};surface=0x{t["card"][1:]};muted=0x{t["muted"][1:]};'
            themes += ''.join(f'colors[{i}]=0x{t["steps"][i][1:]};inks[{i}]=0x{t["inks"][i][1:]};' for i in range(4)) + '}\n'
        themes += '}\n'

    code = r'''
auto hidden=[](lv_obj_t *o){return lv_obj_has_flag(o,LV_OBJ_FLAG_HIDDEN);};
auto hide=[](lv_obj_t *o,bool yes){if(yes)lv_obj_add_flag(o,LV_OBJ_FLAG_HIDDEN);else lv_obj_clear_flag(o,LV_OBJ_FLAG_HIDDEN);};
auto rect=[](lv_obj_t *o,int x,int y,int w,int h){lv_obj_set_pos(o,x,y);lv_obj_set_size(o,w,h);};
auto font=[](lv_obj_t *o,const lv_font_t *f){lv_obj_set_style_text_font(o,f,0);};
// Light numerals carry digits and symbols only; words keep the regular face.
auto plain=[](lv_obj_t *o){for(const char *p=lv_label_get_text(o);*p;p++)if(isalpha((unsigned char)*p))return false;return true;};
if(id(saved_design).empty())return;
const bool square=SQUARE;
// Positions set earlier in this render are styles; lv_obj_get_x/y/width/height still report the last drawn frame.
auto style_y=[](lv_obj_t *o){return int(lv_obj_get_style_y(o,LV_PART_MAIN));};
auto style_h=[](lv_obj_t *o){return int(lv_obj_get_style_height(o,LV_PART_MAIN));};
auto style_w=[](lv_obj_t *o){return int(lv_obj_get_style_width(o,LV_PART_MAIN));};
bool home=id(active_module).empty(),settings=id(active_module)=="settings";
std::string palette,mode,layout,room,kind;std::vector<std::string> ids;int selected_pos=0,selected_items=0;
alcove_display::DesignCache::instance().parse(id(saved_design),[&](JsonObject d)->bool{
 palette=d["palette"].as<std::string>();mode=d["mode"].as<std::string>();layout=d["layout"].as<std::string>();room=d["room_name"].as<std::string>();
 for(JsonObject m:d["modules"].as<JsonArray>())if(m["enabled"].as<bool>()){std::string mid=m["id"].as<std::string>();if(mid==id(active_module)){kind=m["type"].as<std::string>();selected_pos=ids.size();selected_items=m["items"].size();}ids.push_back(mid);}
 return true;});
uint32_t bg=0,fg=0,surface=0,muted=0,colors[4]={0,0,0,0},inks[4]={0,0,0,0};
THEMES
const lv_color_t FG=lv_color_hex(fg),MUTED=lv_color_hex(muted),SURFACE=lv_color_hex(surface);
// Tonal fill: a few percent of the text color over the background, never a bordered white box.
const lv_color_t TONAL=lv_color_mix(FG,lv_color_hex(bg),mode=="light"?20:32);
const bool rows=layout=="large_buttons",fresh=!id(saved_context).empty()&&millis()-id(context_received)<30000;
auto accent=[&](int position){return lv_color_hex(colors[position%4]);};
auto accent_ink=[&](int position){return lv_color_hex(inks[position%4]);};

if(home){
 // Header: Light clock, quiet date, SemiBold room; the home icon keeps its top-right spot.
 auto *clock=id(design_clock);hide(clock,false);lv_obj_set_style_text_align(clock,LV_TEXT_ALIGN_LEFT,0);lv_label_set_long_mode(clock,LV_LABEL_LONG_CLIP);
 lv_obj_set_style_text_color(id(design_date),MUTED,0);lv_label_set_long_mode(id(design_date),LV_LABEL_LONG_DOT);lv_label_set_long_mode(id(design_room),LV_LABEL_LONG_DOT);
 if(rows){
  font(clock,id(design_light_42)->get_lv_font());lv_obj_set_pos(clock,20,2);lv_obj_set_size(clock,LV_SIZE_CONTENT,LV_SIZE_CONTENT);lv_obj_update_layout(clock);
  int clock_w=lv_obj_get_width(clock);font(id(design_date),id(design_font_16)->get_lv_font());rect(id(design_date),20+clock_w+14,30,std::max(40,300-clock_w),24);
  font(id(design_room),id(design_semi_22)->get_lv_font());rect(id(design_room),20,60,356,32);
  rect(id(design_settings),396,44,64,64);
  if(!hidden(id(alcove_wordmark))){lv_obj_update_layout(id(alcove_wordmark));int word=lv_obj_get_width(id(alcove_wordmark));lv_obj_set_pos(id(alcove_wordmark),452-word,16);lv_obj_set_pos(id(alcove_dot),452,16);}
  lv_obj_set_pos(id(design_logo),412,4);lv_obj_set_pos(id(design_initials),396,0);lv_obj_set_height(id(design_initials),44);
 }else if(square){
  font(clock,id(design_light_52)->get_lv_font());lv_obj_set_pos(clock,20,4);lv_obj_set_size(clock,260,LV_SIZE_CONTENT);
  font(id(design_date),id(design_font_16)->get_lv_font());rect(id(design_date),20,68,300,22);
  font(id(design_room),id(design_semi_22)->get_lv_font());rect(id(design_room),20,92,356,32);
 }else{
  font(clock,id(design_light_64)->get_lv_font());lv_obj_set_pos(clock,20,20);lv_obj_set_size(clock,320,LV_SIZE_CONTENT);
  font(id(design_date),id(design_font_18)->get_lv_font());rect(id(design_date),20,104,350,28);
  font(id(design_room),id(design_semi_26)->get_lv_font());rect(id(design_room),20,150,356,44);
 }
 // Readings: one line of value + quiet label, the label swapped for a stale/unavailable marker when needed.
 lv_obj_t *cells[]={id(reading_cell_0),id(reading_cell_1),id(reading_cell_2),id(reading_cell_3)};
 lv_obj_t *rlabels[]={id(reading_label_0),id(reading_label_1),id(reading_label_2),id(reading_label_3)};
 lv_obj_t *rvalues[]={id(reading_value_0),id(reading_value_1),id(reading_value_2),id(reading_value_3)};
 lv_obj_t *rmarkers[]={id(reading_marker_0),id(reading_marker_1),id(reading_marker_2),id(reading_marker_3)};
 int reading_y=rows?112:square?136:236;
 // Equal columns: the value, with its label beneath it, whatever the number of readings.
 // A reading with nothing to show gives up its column instead of saying Unavailable.
 for(int i=0;i<4;i++){std::string marker=lv_label_get_text(rmarkers[i]);if(marker=="Unavailable"||marker=="Offline")hide(cells[i],true);}
 int reading_count=0;for(auto *cell:cells)if(!hidden(cell))reading_count++;
 const int reading_w=440/std::max(1,reading_count);int reading_at=0;
 for(int i=0;i<4;i++){if(hidden(cells[i]))continue;const int w=reading_w-8;rect(cells[i],20+reading_at*reading_w,reading_y,w,56);reading_at++;
  font(rvalues[i],id(design_font_26)->get_lv_font());rect(rvalues[i],0,0,w,34);lv_label_set_long_mode(rvalues[i],LV_LABEL_LONG_DOT);
  std::string marker=lv_label_get_text(rmarkers[i]);if(!marker.empty())lv_label_set_text(rlabels[i],marker.c_str());
  font(rlabels[i],id(design_font_16)->get_lv_font());rect(rlabels[i],0,34,w,22);lv_label_set_long_mode(rlabels[i],LV_LABEL_LONG_DOT);lv_obj_set_style_text_color(rlabels[i],MUTED,0);hide(rmarkers[i],true);}
 // Tiles and rows: full module color only while active; otherwise a quiet card with a colored icon chip.
 std::vector<std::pair<bool,std::string>> live(ids.size(),{false,""});
 if(fresh)json::parse_json(id(saved_context),[&](JsonObject ctx)->bool{for(JsonObject v:ctx["modules"].as<JsonArray>()){std::string mid=v["id"].as<std::string>();for(size_t i=0;i<ids.size();i++)if(ids[i]==mid)live[i]={v["active"].as<bool>(),v["badge"].as<std::string>()};}return true;});
 lv_obj_t *tiles[]={TILES};lv_obj_t *titles[]={TITLES};lv_obj_t *summaries[]={SUMMARIES};lv_obj_t *icons[]={ICONS};lv_obj_t *chips[]={CHIPS};lv_obj_t *badges[]={BADGES};
 for(int i=0;i<12&&i<int(ids.size());i++){if(hidden(tiles[i]))continue;
  bool on=live[i].first;lv_color_t fill=on?accent(i):SURFACE,text=on?accent_ink(i):FG;
  lv_obj_set_style_bg_color(tiles[i],fill,0);lv_obj_set_style_text_color(tiles[i],text,0);lv_obj_set_style_border_width(tiles[i],0,0);lv_obj_set_style_shadow_width(tiles[i],0,0);
  lv_obj_set_style_text_color(titles[i],text,0);lv_obj_set_style_text_color(summaries[i],on?text:MUTED,0);
  bool tall=!rows&&(!square||style_h(tiles[i])>=150);font(titles[i],(rows||!tall)?id(design_semi_22)->get_lv_font():id(design_semi_26)->get_lv_font());
  if(!on){lv_obj_set_style_bg_color(chips[i],accent(i),0);lv_obj_set_style_bg_opa(chips[i],LV_OPA_COVER,0);lv_obj_set_style_border_width(chips[i],0,0);lv_obj_set_style_img_recolor(icons[i],accent_ink(i),0);}
  else{lv_obj_set_style_border_width(chips[i],0,0);lv_obj_set_style_img_recolor(icons[i],text,0);}
  for(uint32_t k=0;k<lv_obj_get_child_count(tiles[i]);k++){lv_obj_t *child=lv_obj_get_child(tiles[i],k);if(lv_obj_check_type(child,&lv_line_class))lv_obj_set_style_line_color(child,on?text:accent(i),0);}
  // The summary already says what is on; only a finished timer earns a pill.
  bool finished=live[i].second=="Finished";hide(badges[i],!finished||rows);if(finished){lv_obj_set_style_bg_color(badges[i],on?lv_color_hex(0xFFFFFF):accent(i),0);lv_obj_set_style_bg_opa(badges[i],LV_OPA_COVER,0);lv_obj_set_style_text_color(badges[i],on?accent(i):accent_ink(i),0);}
 }
 return;
}
if(settings)return;

// Title bar: Back, title over "room · time", Home and Settings. The footer is gone.
int bar_y=square?12:20;
const bool deeper=kind=="lighting"?!id(lighting_scene_room).empty():kind=="climate"?id(climate_more):id(extra_options)!=0||(!id(extra_selected).empty()&&selected_items>1);
rect(id(design_back),8,bar_y,64,64);rect(id(design_home),332,bar_y,64,64);rect(id(design_settings),396,bar_y,64,64);hide(id(design_home),!deeper);
const int title_w=deeper?248:312;
for(auto *o:{id(design_back),id(design_home),id(design_settings)}){lv_obj_set_style_bg_opa(o,LV_OPA_TRANSP,0);lv_obj_set_style_border_width(o,0,0);lv_obj_set_style_shadow_width(o,0,0);
 for(uint32_t k=0;k<lv_obj_get_child_count(o);k++){lv_obj_t *child=lv_obj_get_child(o,k);if(lv_obj_check_type(child,&lv_label_class))hide(child,true);else if(lv_obj_check_type(child,&lv_image_class)){lv_obj_center(child);lv_obj_set_style_img_recolor_opa(child,LV_OPA_COVER,0);lv_obj_set_style_img_recolor(child,FG,0);}}}
auto *title=id(module_detail_title);rect(title,80,square?14:20,title_w,square?38:44);font(title,square?id(design_semi_26)->get_lv_font():id(design_semi_30)->get_lv_font());lv_label_set_long_mode(title,LV_LABEL_LONG_DOT);lv_obj_set_style_text_color(title,FG,0);
std::string subtitle=room;std::string now=lv_label_get_text(id(design_clock));if(!now.empty()&&now.find("--")==std::string::npos)subtitle+=" · "+now;
lv_label_set_text(id(design_room),subtitle.c_str());rect(id(design_room),80,square?52:64,title_w,26);font(id(design_room),id(design_font_18)->get_lv_font());lv_label_set_long_mode(id(design_room),LV_LABEL_LONG_DOT);lv_obj_set_style_text_color(id(design_room),MUTED,0);
hide(id(design_clock),true);
for(auto *o:{id(design_logo),id(design_initials),id(alcove_wordmark),id(alcove_dot)})hide(o,true);
// Content uses the space the footer released.
if(square){
 if(kind=="lighting"){rect(id(lighting_list),20,92,440,hidden(id(control_status))||!*lv_label_get_text(id(control_status))?388:328);}
 else if(kind=="climate"){for(auto *o:{id(climate_controls_layer),id(climate_options_layer)})rect(o,20,92,440,340);}
 else{rect(id(extra_layer),20,92,440,336);}
 rect(id(control_status),20,432,440,24);
}else{
 if(kind=="lighting"){int top=style_y(id(lighting_list));lv_obj_set_height(id(lighting_list),(hidden(id(control_status))||!*lv_label_get_text(id(control_status))?800:744)-top);rect(id(control_status),20,752,440,24);}
}
lv_obj_set_style_text_color(id(control_status),MUTED,0);

// Button roles. Primary: the page's main action, filled with the module color. Secondary: tonal, no border.
auto primary=[&](lv_obj_t *o){lv_obj_set_style_bg_color(o,accent(selected_pos),0);lv_obj_set_style_bg_opa(o,LV_OPA_COVER,0);lv_obj_set_style_text_color(o,accent_ink(selected_pos),0);lv_obj_set_style_border_width(o,0,0);};
auto tonal=[&](lv_obj_t *o){lv_obj_set_style_bg_color(o,TONAL,0);lv_obj_set_style_bg_opa(o,LV_OPA_COVER,0);lv_obj_set_style_text_color(o,FG,0);lv_obj_set_style_border_width(o,0,0);};
std::function<void(lv_obj_t*)> restyle=[&](lv_obj_t *o){for(uint32_t k=0;k<lv_obj_get_child_count(o);k++){lv_obj_t *child=lv_obj_get_child(o,k);
 if(lv_obj_check_type(child,&lv_button_class)){lv_obj_set_style_shadow_width(child,0,0);if(lv_obj_get_style_bg_opa(child,LV_PART_MAIN)>=LV_OPA_50&&lv_color_eq(lv_obj_get_style_bg_color(child,LV_PART_MAIN),SURFACE))tonal(child);lv_obj_set_style_border_width(child,0,0);}
 restyle(child);}};
for(auto *root:{id(climate_controls_layer),id(climate_options_layer),id(extra_layer),id(lighting_list)})if(!hidden(root))restyle(root);
for(auto *o:{id(climate_minus),id(climate_plus)})lv_obj_set_style_radius(o,style_h(o)/2,0);
lv_obj_t *actions[]={id(extra_button_0),id(extra_button_1),id(extra_button_2),id(extra_button_3),id(extra_button_4)};
const std::string *verbs[]={&id(extra_action_0),&id(extra_action_1),&id(extra_action_2),&id(extra_action_3),&id(extra_action_4)};
for(int i=0;i<5;i++){if(hidden(actions[i]))continue;const std::string &verb=*verbs[i];
 if(verb=="start"||verb=="pause"||verb=="resume"||verb=="dismiss"||(kind=="music"&&verb=="play"))primary(actions[i]);
 else if(lv_obj_get_style_bg_opa(actions[i],LV_PART_MAIN)>=LV_OPA_50&&verb!="play"&&verb!="pause")tonal(actions[i]);}

// Big values in Light tabular numerals, re-centred on the box the page renderer chose.
auto numeric=[&](lv_obj_t *o,const lv_font_t *f){if(!plain(o))return;font(o,f);int h=style_h(o);if(h<=0||h==LV_SIZE_CONTENT)return;int cy=style_y(o)+h/2;lv_obj_set_height(o,LV_SIZE_CONTENT);lv_obj_update_layout(o);lv_obj_set_y(o,cy-lv_obj_get_height(o)/2);};
if(kind=="climate")numeric(id(thermostat_current),square?id(design_light_42)->get_lv_font():id(design_light_96)->get_lv_font());

bool page=!hidden(id(extra_layer))&&hidden(id(extra_item_0));
bool timer=page&&kind=="timer"&&!id(extra_options);hide(id(timer_ring),!timer);
if(page&&(kind=="timer"||kind=="weather"))hide(id(extra_title),true);
if(page&&kind=="weather")numeric(id(extra_value),square?id(design_light_52)->get_lv_font():id(design_light_64)->get_lv_font());
if(page&&kind=="music")font(id(extra_title),id(design_semi_26)->get_lv_font());
// Artwork sits beside the track details when Home Assistant has sent it for the speaker on screen.
bool art=false;
if(page&&kind=="music"&&!id(extra_options)){
 std::string target=id(extra_selected);
 if(target.empty()&&fresh)json::parse_json(id(saved_context),[&](JsonObject ctx)->bool{for(JsonObject m:ctx["controls"].as<JsonArray>())if(m["id"].as<std::string>()==id(active_module))for(JsonObject t:m["targets"].as<JsonArray>()){target=t["id"].as<std::string>();return true;}return true;});
 art=alcove_display::Artwork::instance().shows(id(active_module)+"/"+target);
}
hide(id(music_artwork),!art);
if(art){auto *image=id(music_artwork);int side=square?72:120;lv_image_set_src(image,alcove_display::Artwork::instance().image());lv_image_set_inner_align(image,LV_IMAGE_ALIGN_STRETCH);rect(image,0,0,side,side);lv_obj_set_style_radius(image,12,0);lv_obj_set_style_clip_corner(image,true,0);
 int x=side+16,w=440-x;
 if(square){rect(id(extra_value),x,4,w,36);lv_label_set_long_mode(id(extra_value),LV_LABEL_LONG_DOT);rect(id(extra_secondary),x,44,w,24);}
 else{int y=4;for(auto *o:{id(extra_title),id(extra_value),id(extra_secondary)}){if(hidden(o))continue;lv_obj_set_pos(o,x,y);lv_obj_set_width(o,w);lv_label_set_long_mode(o,LV_LABEL_LONG_DOT);lv_obj_set_height(o,o==id(extra_secondary)?28:36);y+=o==id(extra_secondary)?32:40;}}
}
if(timer){
 // Countdown ring: the remaining share of the timer's duration, or full while choosing a preset.
 int remaining=-1,total=0;std::string state="idle";
 if(fresh)json::parse_json(id(saved_context),[&](JsonObject ctx)->bool{for(JsonObject m:ctx["controls"].as<JsonArray>())if(m["id"].as<std::string>()==id(active_module))for(JsonObject t:m["targets"].as<JsonArray>()){if(!id(extra_selected).empty()&&t["id"].as<std::string>()!=id(extra_selected))continue;state=t["state"].as<std::string>();if(t["remaining"].is<int>())remaining=t["remaining"].as<int>();total=t["duration"].as<int>();return true;}return true;});
 if(state=="active"&&remaining>=0)remaining=std::max(0,remaining-int(uint32_t(millis()-id(context_received))/1000));
 if(total<=0)total=id(timer_minutes)*60;int value=state=="idle"||remaining<0?1000:std::min(1000,remaining*1000/std::max(1,total));
 auto *ring=id(timer_ring);lv_arc_set_value(ring,value);
 int ring_w=square?14:16;
 lv_obj_set_style_arc_width(ring,ring_w,LV_PART_MAIN);lv_obj_set_style_arc_width(ring,ring_w,LV_PART_INDICATOR);lv_obj_set_style_arc_rounded(ring,true,LV_PART_INDICATOR);
 lv_obj_set_style_arc_color(ring,TONAL,LV_PART_MAIN);lv_obj_set_style_arc_color(ring,colors[selected_pos%4]==surface?FG:accent(selected_pos),LV_PART_INDICATOR);
 lv_obj_set_style_bg_opa(ring,LV_OPA_TRANSP,LV_PART_KNOB);lv_obj_set_style_pad_all(ring,0,LV_PART_KNOB);lv_obj_set_style_bg_opa(ring,LV_OPA_TRANSP,0);
 lv_obj_t *presets[]={id(timer_preset_0),id(timer_preset_1),id(timer_preset_2),id(timer_preset_3),id(timer_preset_4),id(timer_preset_5)};
 std::vector<lv_obj_t*> rest;lv_obj_t *main_action=nullptr;
 for(int i=0;i<5;i++){if(hidden(actions[i]))continue;const std::string &verb=*verbs[i];if(!main_action&&(verb=="start"||verb=="pause"||verb=="resume"||verb=="dismiss"))main_action=actions[i];else rest.push_back(actions[i]);}
 if(square){
  rect(ring,0,0,180,180);rect(id(extra_value),0,52,180,LV_SIZE_CONTENT);font(id(extra_value),plain(id(extra_value))?id(design_light_42)->get_lv_font():id(design_semi_26)->get_lv_font());lv_obj_set_style_text_align(id(extra_value),LV_TEXT_ALIGN_CENTER,0);
  rect(id(extra_secondary),10,112,160,24);font(id(extra_secondary),id(design_font_16)->get_lv_font());
  if(main_action)rect(main_action,196,0,244,64);
  int n=rest.size();for(int i=0;i<n;i++){int w=(244-12*(n-1))/n;rect(rest[i],196+i*(w+12),76,w,64);}
  for(int i=0;i<6;i++)rect(presets[i],(i%3)*150,196+(i/3)*72,140,64);
 }else{
  const int ring_size=320,ring_x=(440-ring_size)/2,idle_rows=hidden(presets[0])?0:156,ring_y=std::max(0,(650-(ring_size+24+72+idle_rows))/2);
  rect(ring,ring_x,ring_y,ring_size,ring_size);rect(id(extra_value),ring_x,ring_y+ring_size/2-48,ring_size,LV_SIZE_CONTENT);font(id(extra_value),plain(id(extra_value))?id(design_light_64)->get_lv_font():id(design_semi_30)->get_lv_font());lv_obj_set_style_text_align(id(extra_value),LV_TEXT_ALIGN_CENTER,0);
  rect(id(extra_secondary),ring_x+20,ring_y+ring_size/2+40,ring_size-40,28);font(id(extra_secondary),id(design_font_18)->get_lv_font());
  std::vector<lv_obj_t*> row=rest;if(main_action)row.insert(row.begin()+std::min<size_t>(1,row.size()),main_action);
  int n=row.size();const int row_y=ring_y+ring_size+24;for(int i=0;i<n;i++){int w=(440-10*(n-1))/n;rect(row[i],i*(w+10),row_y,w,72);}
  for(int i=0;i<6;i++)rect(presets[i],(i%3)*150,row_y+88+(i/3)*76,140,64);
 }
 lv_obj_set_style_text_align(id(extra_secondary),LV_TEXT_ALIGN_CENTER,0);lv_obj_set_style_text_color(id(extra_secondary),MUTED,0);
 lv_obj_move_background(ring);
}
'''
    for token, prefix in [('TILES', 'module_tile_'), ('TITLES', 'module_title_'), ('SUMMARIES', 'module_summary_'),
                          ('ICONS', 'module_icon_'), ('CHIPS', 'module_chip_'), ('BADGES', 'module_badge_')]:
        code = code.replace(token, ','.join('id(' + prefix + str(i) + ')' for i in range(12)))
    code = code.replace('THEMES', themes).replace('SQUARE', 'true' if square else 'false')
    next(s for s in c['script'] if s['id'] == 'render_design')['then'].append({'lambda': Lambda(code)})

    # Press feedback: every button settles 3 px inward while held, with a short eased transition.
    press = r'''
static const lv_style_prop_t props[]={LV_STYLE_TRANSFORM_WIDTH,LV_STYLE_TRANSFORM_HEIGHT,LV_STYLE_PROP_INV};
static lv_style_transition_dsc_t transition;lv_style_transition_dsc_init(&transition,props,lv_anim_path_ease_out,90,0,nullptr);
std::function<void(lv_obj_t*)> visit=[&](lv_obj_t *o){for(uint32_t k=0;k<lv_obj_get_child_count(o);k++){lv_obj_t *child=lv_obj_get_child(o,k);
 if(lv_obj_check_type(child,&lv_button_class)){lv_obj_set_style_transform_width(child,-3,LV_STATE_PRESSED);lv_obj_set_style_transform_height(child,-3,LV_STATE_PRESSED);lv_obj_set_style_transition(child,&transition,0);lv_obj_set_style_transition(child,&transition,LV_STATE_PRESSED);}
 visit(child);}};
visit(lv_screen_active());'''
    c['esphome']['on_boot']['then'].append({'lambda': Lambda(press)})

    tick = r'''
auto *layer=id(ambient_layer);
// No clock over a playing Music page: it dims in place.
bool show=id(idle_latched)&&!id(music_playing)&&!id(saved_design).empty()&&!alcove_setup::UI::instance().visible;
if(!show){if(!lv_obj_has_flag(layer,LV_OBJ_FLAG_HIDDEN))lv_obj_add_flag(layer,LV_OBJ_FLAG_HIDDEN);return;}
lv_obj_set_style_bg_color(layer,lv_obj_get_style_bg_color(lv_screen_active(),LV_PART_MAIN),0);
lv_color_t fg=lv_obj_get_style_text_color(id(module_detail_title),LV_PART_MAIN),quiet=lv_obj_get_style_text_color(id(design_date),LV_PART_MAIN);
lv_obj_set_style_text_color(id(ambient_clock),fg,0);lv_obj_set_style_text_color(id(ambient_date),quiet,0);lv_obj_set_style_text_color(id(ambient_detail),quiet,0);
lv_label_set_text(id(ambient_clock),lv_label_get_text(id(design_clock)));lv_label_set_text(id(ambient_date),lv_label_get_text(id(design_date)));
// Weather when a Weather module is set up, otherwise the outside reading.
std::string weather,outside;std::vector<std::string> weather_ids;
alcove_display::DesignCache::instance().parse(id(saved_design),[&](JsonObject d)->bool{for(JsonObject m:d["modules"].as<JsonArray>())if(m["enabled"].as<bool>()&&m["type"].as<std::string>()=="weather")weather_ids.push_back(m["id"].as<std::string>());return true;});
if(millis()-id(context_received)<1800000)json::parse_json(id(saved_context),[&](JsonObject ctx)->bool{
 for(JsonObject v:ctx["modules"].as<JsonArray>())if(weather.empty()&&v["available"].as<bool>()&&std::find(weather_ids.begin(),weather_ids.end(),v["id"].as<std::string>())!=weather_ids.end())weather=v["value"].as<std::string>();
 for(JsonObject r:ctx["readings"].as<JsonArray>())if(r["id"].as<std::string>()=="outside"&&r["available"].as<bool>())outside=r["value"].as<std::string>()+" outside";
 return true;});
lv_label_set_text(id(ambient_detail),(weather.empty()?outside:weather).c_str());
if(lv_obj_has_flag(layer,LV_OBJ_FLAG_HIDDEN)){lv_obj_clear_flag(layer,LV_OBJ_FLAG_HIDDEN);lv_obj_move_foreground(layer);lv_obj_move_foreground(id(idle_wake_shield));}'''
    c['interval'].append({'interval': '1s', 'then': [{'lambda': Lambda(tick)}]})
