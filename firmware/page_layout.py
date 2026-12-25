"""Final layout pass for module pages: content fills the height the display actually has.

Runs after every other pass, so it is the one place that decides where page content
sits. Controls anchor to the bottom of the page and the page's own content takes
whatever height is left; lists scroll rather than page. Timer, Weather and Tides lay
themselves out from PAGE_HEIGHT.
"""

# Height of a module page below its title bar, leaving the status line beneath it.
PAGE_HEIGHT = {'portrait': 650, 'square': 336}
PAGE_TOP = {'portrait': 94, 'square': 92}


def augment(c, Lambda, profile=None):
    square = profile is not None
    height = PAGE_HEIGHT['square' if square else 'portrait']
    top = PAGE_TOP['square' if square else 'portrait']

    def walk(items):
        for item in items:
            node = next(iter(item.values()))
            yield node
            yield from walk(node.get('widgets', []))
    layer = next(n for n in walk(c['lvgl']['widgets']) if n.get('id') == 'extra_layer')
    layer.update(y=top, height=height)

    code = r'''
if(id(active_module).empty()||id(active_module)=="settings"||id(saved_design).empty())return;
auto hidden=[](lv_obj_t *o){return lv_obj_has_flag(o,LV_OBJ_FLAG_HIDDEN);};
auto hide=[](lv_obj_t *o,bool yes){if(yes)lv_obj_add_flag(o,LV_OBJ_FLAG_HIDDEN);else lv_obj_clear_flag(o,LV_OBJ_FLAG_HIDDEN);};
auto rect=[](lv_obj_t *o,int x,int y,int w,int h){lv_obj_set_pos(o,x,y);lv_obj_set_size(o,w,h);};
auto font=[](lv_obj_t *o,const lv_font_t *f){lv_obj_set_style_text_font(o,f,0);};
auto align=[](lv_obj_t *o,lv_text_align_t a){lv_obj_set_style_text_align(o,a,0);};
const bool square=SQUARE;const int H=HEIGHT;
if(!square)rect(id(control_status),20,752,440,24);
std::string kind;
alcove_display::DesignCache::instance().parse(id(saved_design),[&](JsonObject d)->bool{for(JsonObject m:d["modules"].as<JsonArray>())if(m["id"].as<std::string>()==id(active_module))kind=m["type"].as<std::string>();return true;});
if(kind.empty()||kind=="lighting"||kind=="climate"||hidden(id(extra_layer)))return;
rect(id(extra_layer),20,TOP,440,H);lv_obj_clear_flag(id(extra_layer),LV_OBJ_FLAG_SCROLLABLE);
// Lists run to the bottom of the screen. Each row reports its own state, so the status line isn't needed.
if(!hidden(id(extra_item_0))){lv_obj_set_height(id(extra_layer),H+(square?52:56));lv_obj_add_flag(id(extra_layer),LV_OBJ_FLAG_SCROLLABLE);hide(id(control_status),true);return;}
lv_obj_set_style_text_font(lv_obj_get_child(id(extra_button_1),0),id(design_font_18)->get_lv_font(),0);
// The selected item's name belongs in the title bar, on both display sizes.
if(!hidden(id(extra_title))){lv_label_set_text(id(module_detail_title),lv_label_get_text(id(extra_title)));hide(id(extra_title),true);}
if(kind=="timer"||kind=="weather"||kind=="tides")return;
lv_obj_t *actions[]={id(extra_button_0),id(extra_button_1),id(extra_button_2),id(extra_button_3),id(extra_button_4)};
const bool note=*lv_label_get_text(id(extra_note));
if(note&&!hidden(id(extra_note))&&kind!="security"){lv_label_set_text(id(control_status),lv_label_get_text(id(extra_note)));hide(id(control_status),false);}
if(kind!="security")hide(id(extra_note),true);
for(auto *o:{id(extra_value),id(extra_secondary)}){align(o,LV_TEXT_ALIGN_CENTER);lv_label_set_long_mode(o,LV_LABEL_LONG_WRAP);}
const bool has_secondary=*lv_label_get_text(id(extra_secondary));

if(kind=="music"){
 static std::string list_page;std::string page=id(active_module)+":"+id(extra_selected)+":"+std::to_string(id(extra_options));
 if(id(extra_options)){
  // Sources and Speaker group: the title says where you are and the list takes the page.
  lv_label_set_text(id(module_detail_title),id(extra_options)==2?"Speaker group":"Sources");
  hide(id(extra_value),true);for(int i=0;i<3;i++)hide(actions[i],true);hide(actions[4],true);hide(id(extra_slider),true);hide(id(extra_slider_label),true);
  // Lists run to the bottom of the screen; the gap at the top keeps them clear of the title.
  const int full=H+(square?28:36);lv_obj_set_height(id(extra_layer),full);
  int bottom=full;if(!hidden(actions[3])){rect(actions[3],0,full-64,440,64);bottom=full-76;}
  rect(id(music_list),0,12,440,bottom-12);
  lv_obj_t *rows[]={MUSIC_ROWS};int count=0;for(auto *o:rows)if(!hidden(o))count++;
  const bool scrolls=count*76-12>bottom-12;for(auto *o:rows)lv_obj_set_width(o,scrolls?424:440);
  hide(id(extra_secondary),!has_secondary);rect(id(extra_secondary),0,bottom/2-40,440,80);lv_obj_set_style_text_font(id(extra_secondary),id(design_font_22)->get_lv_font(),0);
  if(page!=list_page)lv_obj_scroll_to_y(id(music_list),0,LV_ANIM_OFF);
  list_page=page;return;
 }
 list_page=page;
 // Now playing. Bottom up: Sources and Group, volume, transport; the track takes what is left.
 lv_obj_set_style_text_font(id(extra_secondary),id(design_font_18)->get_lv_font(),0);
 int y=H;const bool sources=!hidden(actions[3]),groups=!hidden(actions[4]);
 if(sources||groups){y-=64;int w=sources&&groups?214:440;rect(actions[3],0,y,w,64);rect(actions[4],sources&&groups?226:0,y,w,64);y-=square?12:24;}
 const bool mute=!hidden(id(music_mute)),volume=!hidden(id(extra_slider));
 y-=64;rect(id(music_mute),376,y,64,64);
 const int label_w=square?116:0,slider_x=label_w,slider_w=440-label_w-(mute?76:0);
 if(volume)rect(id(extra_slider),slider_x,y+8,slider_w,48);
 if(!volume)rect(id(extra_slider_label),0,y,mute?364:440,64);
 else if(square)rect(id(extra_slider_label),0,y+8,label_w-8,48);
 else{rect(id(extra_slider_label),0,y-32,440,28);y-=32;}
 lv_label_set_long_mode(id(extra_slider_label),LV_LABEL_LONG_WRAP);lv_obj_set_style_text_font(id(extra_slider_label),id(design_font_16)->get_lv_font(),0);
 y-=(square?8:16)+88;
 rect(actions[1],176,y,88,88);rect(actions[0],56,y+12,72,64);rect(actions[2],312,y+12,72,64);
 const int area=y-(square?8:16);const bool art=!hidden(id(music_artwork));
 if(square){
  // Beside the artwork when there is some, otherwise across the top.
  const int x=art?88:0,w=440-x;if(art)rect(id(music_artwork),0,0,72,72);
  for(auto *o:{id(extra_value),id(extra_secondary)})align(o,art?LV_TEXT_ALIGN_LEFT:LV_TEXT_ALIGN_CENTER);
  rect(id(extra_value),x,0,w,44);font(id(extra_value),id(design_font_26)->get_lv_font());lv_label_set_long_mode(id(extra_value),LV_LABEL_LONG_DOT);
  rect(id(extra_secondary),x,46,w,26);lv_label_set_long_mode(id(extra_secondary),LV_LABEL_LONG_DOT);
 }else if(art){
  const int side=std::min(area-112,280);rect(id(music_artwork),(440-side)/2,0,side,side);
  rect(id(extra_value),0,side+12,440,68);font(id(extra_value),id(design_font_26)->get_lv_font());
  rect(id(extra_secondary),0,side+80,440,28);lv_label_set_long_mode(id(extra_secondary),LV_LABEL_LONG_DOT);
 }else{
  // Measured, so one line of track name and the artist sit together.
  font(id(extra_value),id(design_font_34)->get_lv_font());lv_obj_set_width(id(extra_value),440);lv_obj_set_height(id(extra_value),LV_SIZE_CONTENT);lv_obj_update_layout(id(extra_value));
  const int value_h=std::min(92,int(lv_obj_get_height(id(extra_value)))),block=value_h+(has_secondary?36:0),at=std::max(0,(area-block)/2);
  rect(id(extra_value),0,at,440,value_h);
  rect(id(extra_secondary),0,at+value_h+8,440,28);lv_label_set_long_mode(id(extra_secondary),LV_LABEL_LONG_DOT);
 }
 return;
}
font(id(extra_value),id(design_font_34)->get_lv_font());lv_obj_set_style_text_font(id(extra_secondary),id(design_font_18)->get_lv_font(),0);
if(kind=="switches"||kind=="actions"){
 // One decision: what it is now, and one large button.
 const int button_h=square?104:136,at=(H-(52+16+button_h+(has_secondary?44:0)))/2;
 rect(id(extra_value),0,at,440,52);rect(actions[1],0,at+68,440,button_h);
 lv_obj_set_style_text_font(lv_obj_get_child(actions[1],0),id(design_font_26)->get_lv_font(),0);
 hide(id(extra_secondary),!has_secondary);rect(id(extra_secondary),0,at+68+button_h+12,440,32);
 return;
}
if(kind=="covers"){
 const bool slider=!hidden(id(extra_slider)),more=!hidden(actions[3]);bool row=false;for(int i=0;i<3;i++)row|=!hidden(actions[i]);
 const int row_h=square?64:88,total=52+(has_secondary?32:0)+(row?12+row_h:0)+(slider?12+28+48:0)+(more?12+64:0);int y=std::max(0,(H-total)/2);
 rect(id(extra_value),0,y,440,52);y+=52;
 hide(id(extra_secondary),!has_secondary);if(has_secondary){rect(id(extra_secondary),0,y,440,32);y+=32;}
 if(row){y+=12;for(int i=0;i<3;i++)rect(actions[i],i*150,y,140,row_h);y+=row_h;}
 if(slider){y+=12;rect(id(extra_slider_label),0,y,440,28);y+=28;rect(id(extra_slider),0,y,440,48);y+=48;}
 if(more){y+=12;rect(actions[3],0,y,440,64);}
 return;
}
// Read-only pages (Security and anything else with only a value): the value is centred, not stranded at the top.
const int at=std::max(0,(H-(84+(has_secondary?40:0)+(note?70:0)))/2);
rect(id(extra_value),0,at,440,84);
hide(id(extra_secondary),!has_secondary);rect(id(extra_secondary),0,at+88,440,32);
if(note){hide(id(extra_note),false);align(id(extra_note),LV_TEXT_ALIGN_CENTER);rect(id(extra_note),0,at+(has_secondary?128:88),440,60);}
'''
    code = code.replace('MUSIC_ROWS', ','.join(f'id(music_row_{i})' for i in range(12)))
    code = code.replace('SQUARE', 'true' if square else 'false').replace('HEIGHT', str(height)).replace('TOP', str(top))
    next(s for s in c['script'] if s['id'] == 'render_design')['then'].append({'lambda': Lambda(code)})
    # Scrollbars show while scrolling, instead of sitting on top of the cards.
    c['esphome']['on_boot']['then'].append({'lambda': Lambda('for(auto *o:{id(extra_layer),id(lighting_list)})lv_obj_set_scrollbar_mode(o,LV_SCROLLBAR_MODE_ACTIVE);')})
