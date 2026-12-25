"""Rows scroll the entire compact home header and list as one surface."""
def augment(c,Lambda,height):
 children=[]
 roots={'design_clock','design_date','design_room','design_logo','design_initials','alcove_wordmark','alcove_dot','design_settings','empty_home','home_modules'}|{'reading_cell_'+str(i) for i in range(4)}
 for widget in list(c['lvgl']['widgets']):
  node=next(iter(widget.values()))
  if node.get('id') in roots:children.append(widget);c['lvgl']['widgets'].remove(widget)
 c['lvgl']['widgets'].insert(0,{'obj':{'id':'home_surface','x':0,'y':0,'width':480,'height':height-20,'pad_all':0,'border_width':0,'radius':0,'bg_opa':'TRANSP','scrollbar_mode':'AUTO','scroll_dir':'VER','scroll_chain_ver':False,'scroll_chain_hor':False,'widgets':children}})
 code=r'''
auto rect=[](lv_obj_t *o,int x,int y,int w,int h){lv_obj_set_pos(o,x,y);lv_obj_set_size(o,w,h);};
bool home=id(active_module).empty();auto *surface=id(home_surface);if(home)lv_obj_clear_flag(surface,LV_OBJ_FLAG_HIDDEN);else lv_obj_add_flag(surface,LV_OBJ_FLAG_HIDDEN);
for(auto *o:{id(design_room),id(design_settings),id(design_clock)}){auto *parent=home?surface:lv_screen_active();if(lv_obj_get_parent(o)!=parent)lv_obj_set_parent(o,parent);}
if(!home)return;
bool rows=false;int count=0,readings=0;alcove_display::DesignCache::instance().parse(id(saved_design),[&](JsonObject d)->bool{rows=d["layout"].as<std::string>()=="large_buttons";for(JsonObject m:d["modules"].as<JsonArray>())count+=m["enabled"].as<bool>();for(JsonObject r:d["readings"].as<JsonArray>())readings+=r["enabled"].as<bool>();return true;});
if(!rows){lv_obj_clear_flag(id(home_modules),LV_OBJ_FLAG_SCROLL_CHAIN_VER);lv_obj_clear_flag(surface,LV_OBJ_FLAG_SCROLLABLE);lv_obj_scroll_to_y(surface,0,LV_ANIM_OFF);return;}
lv_obj_add_flag(surface,LV_OBJ_FLAG_SCROLLABLE);lv_obj_add_flag(id(home_modules),LV_OBJ_FLAG_SCROLL_CHAIN_VER);lv_obj_clear_flag(id(home_modules),LV_OBJ_FLAG_SCROLLABLE);
rect(id(design_clock),20,8,180,40);lv_obj_set_style_text_font(id(design_clock),id(design_font_34)->get_lv_font(),0);
rect(id(design_date),210,14,174,40);lv_obj_set_style_text_font(id(design_date),id(design_font_16)->get_lv_font(),0);
rect(id(design_room),20,56,296,32);lv_obj_set_style_text_font(id(design_room),id(design_font_22)->get_lv_font(),0);rect(id(design_settings),396,20,64,64);
lv_obj_set_pos(id(design_logo),340,60);lv_img_set_zoom(id(design_logo),128);rect(id(design_initials),324,56,64,40);lv_obj_set_width(id(alcove_wordmark),LV_SIZE_CONTENT);lv_obj_set_height(id(alcove_wordmark),28);lv_obj_update_layout(id(alcove_wordmark));{int word=lv_obj_get_width(id(alcove_wordmark));lv_obj_set_pos(id(alcove_wordmark),382-word,62);lv_obj_set_pos(id(alcove_dot),382,62);}
lv_obj_t *cells[]={id(reading_cell_0),id(reading_cell_1),id(reading_cell_2),id(reading_cell_3)};int visible=0;for(auto *cell:cells)if(!lv_obj_has_flag(cell,LV_OBJ_FLAG_HIDDEN)){rect(cell,20+visible*(440/std::max(1,readings)),96,440/std::max(1,readings),64);visible++;}
lv_obj_t *markers[]={id(reading_marker_0),id(reading_marker_1),id(reading_marker_2),id(reading_marker_3)};for(auto *o:markers){lv_obj_set_y(o,46);lv_obj_set_height(o,18);}
int top=id(readings_shown)?172:104;rect(id(home_modules),20,top,440,std::max(1,count*96));
lv_obj_t *tiles[]={TILES};for(int i=0;i<count&&i<12;i++)rect(tiles[i],0,i*96,440,88);
'''.replace('TILES',','.join('id(module_tile_'+str(i)+')' for i in range(12)))
 next(s for s in c['script'] if s['id']=='render_design')['then'].append({'lambda':Lambda(code)})
