"""Generate schema-2 module firmware from the preserved lighting transport."""
from pathlib import Path
import json
import yaml
HERE=Path(__file__).resolve().parent
class Lambda(str): pass
class Loader(yaml.SafeLoader): pass
class Dumper(yaml.SafeDumper): pass
Loader.add_constructor('!lambda',lambda l,n:Lambda(l.construct_scalar(n)))
Loader.add_constructor('!secret',lambda l,n:l.construct_scalar(n))
Dumper.add_representer(Lambda,lambda d,v:d.represent_scalar('!lambda',str(v),style='|'))
c=yaml.load((HERE/'bedroom-direct.yaml').read_text(),Loader=Loader)
display_profile=globals().get('DISPLAY_PROFILE')
if display_profile is not None:
 for key in ('esp32_hosted','esp_ldo'):c.pop(key,None)
 c.update(globals()['HARDWARE_CONFIG'])
spec=json.loads((HERE.parent/'custom_components/touchscreen_controller/design-spec.json').read_text())
assets='../custom_components/touchscreen_controller/frontend/assets/'
c['esphome']['name']='controller-designer-test'
c['esphome'].setdefault('includes',[]).extend(['<src/misc/cache/instance/lv_image_cache.h>',str(HERE/'design_store.h'),str(HERE/'module_visibility.h')])
c['font']=[{'file':('../firmware/fonts/Manrope-500-tnum.ttf' if size in (26,28,34,52) else assets+'Manrope-400.ttf'),'id':'design_font_'+str(size),'size':size} for size in (16,18,20,22,26,28,34,42,52)]
# Polish type system: Light tabular numerals for clocks, setpoints and countdowns; SemiBold for titles.
c['font'] += [{'file':'../firmware/fonts/Manrope-300-tnum.ttf','id':'design_light_'+str(size),'size':size,'glyphs':' 0123456789:°%.,-–—'} for size in (42,52,64,96)]
c['font'] += [{'file':'../firmware/fonts/Manrope-600.ttf','id':'design_semi_'+str(size),'size':size} for size in (18,22,26,30)]
c['font'] += [{'file':assets+'Manrope-500.ttf','id':'alcove_font_'+str(size),'size':size,'glyphs':'alcove.'} for size in (16,18,22)]
names=sorted({'check','volume-2','volume-x','house','settings','panels-top-left','fan','power','arrow-left','play','pause','skip-back','skip-forward','weather_sun','weather_moon','weather_cloud','weather_rain','weather_snow'} | {v['icon'] for v in spec['module_types'].values()})
c['image']=[{'platform':'file','file':assets+n+'.png','id':'icon_'+n.replace('-','_'),'type':'RGB565','transparency':'alpha_channel','resize':'28x28' if n!='panels-top-left' else '48x48'} for n in names]
c['globals'] += [{'id':name,'type':typ,'initial_value':value} for name,typ,value in [('active_module','std::string','""'),('saved_design','std::string','""'),('saved_context','std::string','""'),('context_received','uint32_t','0'),('design_ack','std::string','""'),('design_accepted','bool','false')]]
c['lvgl']['default_font']='design_font_20'
def label(identity,text,x,y,w,h,size): return {'label':{'id':identity,'text':text,'x':x,'y':y,'width':w,'height':h,'text_font':'design_font_'+str(size),'long_mode':'WRAP'}}
def go(target): return [{'lambda':Lambda('id(active_module)="'+target+'";')},{'script.execute':'render_design'}]
widgets=[label('design_clock','--:--',20,28,300,64,52),label('design_date','Connecting to Home Assistant',20,100,350,30,18),label('design_room','My Room',20,152,356,64,26),{'image':{'id':'design_logo','src':'icon_panels_top_left','x':384,'y':42}},label('design_initials','',376,40,64,64,34),{'button':{'id':'design_settings','x':396,'y':146,'width':64,'height':64,'on_click':go('settings'),'widgets':[{'image':{'id':'settings_icon','src':'icon_settings','align':'CENTER'}}]}},{'button':{'id':'design_home','x':312,'y':716,'width':148,'height':64,'pad_all':0,'border_width':0,'radius':18,'on_click':go(''),'widgets':[{'image':{'id':'home_icon','src':'icon_house','x':24,'y':18}},{'label':{'text':'Home','x':62,'y':18}}]}},label('empty_home','Add a module in Home Assistant to get started.',20,310,440,120,26),label('module_detail_title','Lighting',20,220,440,56,34),label('module_detail_value','Unavailable',20,310,440,220,34),label('settings_note','Edit modules and appearance in Home Assistant.',20,260,440,200,26)]
module_widgets=[]
for i in range(12):
 module_widgets.append({'button':{'id':f'module_tile_{i}','x':20,'y':310,'width':213,'height':176,'pad_all':0,'radius':16,'on_click':[{'lambda':Lambda(f'''json::parse_json(id(saved_design),[&](JsonObject d)->bool {{ int position=0; for(JsonObject m:d["modules"].as<JsonArray>()) if(m["enabled"].as<bool>()) {{ if(position=={i}) {{id(active_module)=m["id"].as<std::string>();break;}} position++; }} return true; }});''')},{'script.execute':'render_design'}],'widgets':[{'obj':{'id':f'module_chip_{i}','x':12,'y':12,'width':52,'height':52,'radius':26,'pad_all':0,'border_width':0,'clickable':False,'scrollable':False}},{'image':{'id':f'module_icon_{i}','src':'icon_lightbulb','x':16,'y':16}},label(f'module_title_{i}','Lighting',16,52,181,76,28),label(f'module_summary_{i}','Unavailable',16,132,181,32,18),{'label':{'id':f'module_badge_{i}','text':'','align':'TOP_RIGHT','x':-14,'y':24,'text_font':'design_font_16','radius':14,'pad_left':12,'pad_right':12,'pad_top':4,'pad_bottom':4,'hidden':True}}]}})
widgets.append({'obj':{'id':'home_modules','x':20,'y':310,'width':440,'height':450,'pad_all':0,'border_width':0,'radius':0,'bg_opa':'TRANSP','scrollbar_mode':'AUTO','scroll_dir':'VER','clip_corner':True,'scroll_chain_ver':False,'scroll_chain_hor':False,'widgets':module_widgets}})
for i in range(4):
 widgets.append({'obj':{'id':f'reading_cell_{i}','x':20,'y':220,'width':110,'height':72,'pad_all':0,'border_width':0,'radius':12,'widgets':[label(f'reading_label_{i}','Out',2,0,106,20,16),label(f'reading_value_{i}','--',2,20,106,30,26),label(f'reading_marker_{i}','',2,50,106,20,16)]}})
widgets += [label('alcove_wordmark','alcove',383,58,45,30,18),label('alcove_dot','.',428,58,10,30,18)]
old=c['lvgl']['widgets']
for i,slot in enumerate(('bed','hall')):
 children=old[i*4:i*4+4]
 for node,y in zip(children,[0,38,30,108]):
  item=next(iter(node.values()));item['x']=0;item['y']=y;item['width']=400
  if 'label' in node:item['text_font']='design_font_22';item['long_mode']='WRAP'
  if 'button' in node:item['x']=148;item['width']=252;item['height']=64
  if 'slider' in node:item['height']=40
 widgets.append({'obj':{'id':slot+'_card','x':20,'y':282+200*i,'width':440,'height':188,'pad_all':12,'border_width':0,'radius':16,'widgets':children}})
c['lvgl']['widgets']=widgets
frame=str(c['api']['actions'][0]['then'][0]['lambda'])
for slot in ('bed','hall'):
 frame=frame.replace('lv_slider_set_value(id('+slot+'_slider),',f'if(x["dimmable"].as<bool>()) lv_obj_clear_flag(id({slot}_slider),LV_OBJ_FLAG_HIDDEN);else lv_obj_add_flag(id({slot}_slider),LV_OBJ_FLAG_HIDDEN);\nlv_slider_set_value(id({slot}_slider),')
frame=frame.replace('return true; });','if(x["clock"].is<const char *>() && x["clock"].as<std::string>().size()<=16)lv_label_set_text(id(design_clock),x["clock"].as<const char *>());if(x["date"].is<const char *>() && x["date"].as<std::string>().size()<=48)lv_label_set_text(id(design_date),x["date"].as<const char *>());return true; });')
for slot in ('bed','hall'):
 frame=frame.replace(f'lv_label_set_text(id({slot}_state), x["state"].as<const char *>());',f'''std::string status=x["status"].as<std::string>();bool pending=status=="pending";lv_label_set_text(id({slot}_state),status=="failed"?"Could not apply":status=="not_confirmed"?"Not confirmed":x["state"].as<std::string>()=="on"?str_sprintf(x["dimmable"].as<bool>()?"On · %d%%":"On",x["brightness"].as<int>()).c_str():x["state"].as<const char *>());''')
 frame=frame.replace(f'lv_slider_set_value(id({slot}_slider), x["brightness"].as<int>(), LV_ANIM_OFF);',f'if(!lv_obj_has_state(id({slot}_slider),LV_STATE_PRESSED)) lv_slider_set_value(id({slot}_slider), x["state"].as<std::string>()=="on"?x["brightness"].as<int>():0, LV_ANIM_OFF);')
 frame=frame.replace(f'if (id({slot}_ready))',f'if (id({slot}_ready) && !pending)').replace(f'if (id({slot}_ready) && x["dimmable"]',f'if (id({slot}_ready) && !pending && x["dimmable"]')
c['api']['actions'][0]['then'][0]['lambda']=Lambda(frame)
# Shared renderer: the same active module instance opens both of its assigned light controls.
show='''auto hide=[](lv_obj_t *o,bool hidden){if(hidden)lv_obj_add_flag(o,LV_OBJ_FLAG_HIDDEN);else lv_obj_clear_flag(o,LV_OBJ_FLAG_HIDDEN);};
lv_obj_t *tiles[]={id(module_tile_0),id(module_tile_1),id(module_tile_2),id(module_tile_3),id(module_tile_4),id(module_tile_5),id(module_tile_6),id(module_tile_7),id(module_tile_8),id(module_tile_9),id(module_tile_10),id(module_tile_11)};
lv_obj_t *titles[]={id(module_title_0),id(module_title_1),id(module_title_2),id(module_title_3),id(module_title_4),id(module_title_5),id(module_title_6),id(module_title_7),id(module_title_8),id(module_title_9),id(module_title_10),id(module_title_11)};
lv_obj_t *summaries[]={id(module_summary_0),id(module_summary_1),id(module_summary_2),id(module_summary_3),id(module_summary_4),id(module_summary_5),id(module_summary_6),id(module_summary_7),id(module_summary_8),id(module_summary_9),id(module_summary_10),id(module_summary_11)};
lv_obj_t *chips[]={CHIPS};
lv_obj_t *badges[]={BADGES};
lv_obj_t *icons[]={id(module_icon_0),id(module_icon_1),id(module_icon_2),id(module_icon_3),id(module_icon_4),id(module_icon_5),id(module_icon_6),id(module_icon_7),id(module_icon_8),id(module_icon_9),id(module_icon_10),id(module_icon_11)};
lv_obj_t *cells[]={id(reading_cell_0),id(reading_cell_1),id(reading_cell_2),id(reading_cell_3)};
lv_obj_t *rlabels[]={id(reading_label_0),id(reading_label_1),id(reading_label_2),id(reading_label_3)};
lv_obj_t *rvalues[]={id(reading_value_0),id(reading_value_1),id(reading_value_2),id(reading_value_3)};
lv_obj_t *rmarkers[]={id(reading_marker_0),id(reading_marker_1),id(reading_marker_2),id(reading_marker_3)};
int scroll_y=lv_obj_get_scroll_y(id(home_modules));for(auto *o:badges)lv_label_set_text(o,"");for(int i=0;i<12;i++)hide(tiles[i],true);for(int i=0;i<4;i++)hide(cells[i],true);hide(id(bed_card),true);hide(id(hall_card),true);hide(id(module_detail_title),true);hide(id(module_detail_value),true);hide(id(settings_note),true);
if(id(saved_design).empty()){hide(id(empty_home),false);return;}
json::parse_json(id(saved_design),[&](JsonObject d)->bool {
std::string palette=d["palette"].as<std::string>(),mode=d["mode"].as<std::string>(),layout=d["layout"].as<std::string>();
uint32_t bg=0,fg=0,surface=0,muted=0,colors[4],inks[4];
'''
for pi,(palette,themes) in enumerate(spec['themes'].items()):
 show+=('if' if pi==0 else 'else if')+f'(palette=="{palette}"){{\n'
 for mi,(mode,t) in enumerate(themes.items()):
  show+=('if' if mi==0 else 'else if')+f'(mode=="{mode}"){{bg=0x{t["background"][1:]};fg=0x{t["text"][1:]};surface=0x{t["card"][1:]};muted=0x{t["muted"][1:]};'
  for i in range(4): show+=f'colors[{i}]=0x{t["steps"][i][1:]};inks[{i}]=0x{t["inks"][i][1:]};'
  show+='}\n'
 show+='}\n'
show=show.replace('CHIPS',','.join(f'id(module_chip_{i})' for i in range(12))).replace('BADGES',','.join(f'id(module_badge_{i})' for i in range(12)))
show+='''lv_obj_set_style_bg_color(lv_scr_act(),lv_color_hex(bg),0);
lv_obj_t *text_objs[]={id(design_clock),id(design_date),id(design_room),id(module_detail_title),id(module_detail_value),id(settings_note),id(empty_home)};
for(auto *o:text_objs)lv_obj_set_style_text_color(o,lv_color_hex(fg),0);
lv_obj_set_style_text_color(id(design_date),lv_color_hex(muted),0);lv_label_set_text(id(design_room),d["room_name"].as<const char *>());
for(auto *o:{id(design_home),id(design_settings),id(bed_card),id(hall_card)}){lv_obj_set_style_bg_color(o,lv_color_hex(surface),0);lv_obj_set_style_text_color(o,lv_color_hex(fg),0);}
for(auto *o:{id(home_icon),id(settings_icon),id(design_logo)}){lv_obj_set_style_img_recolor_opa(o,LV_OPA_COVER,0);lv_obj_set_style_img_recolor(o,lv_color_hex(fg),0);}
lv_obj_set_style_bg_opa(id(design_settings),LV_OPA_TRANSP,0);
auto branding=d["branding"].as<JsonObject>();std::string brand=branding["kind"].as<std::string>();hide(id(design_logo),brand!="image");hide(id(alcove_wordmark),brand!="neutral");hide(id(alcove_dot),brand!="neutral");hide(id(design_initials),brand!="initials");lv_label_set_text(id(design_initials),branding["initials"].as<const char *>());lv_obj_set_style_text_color(id(design_initials),lv_color_hex(fg),0);
std::string brand_size=branding["size"].as<std::string>();
int icon_size=brand_size=="small"?36:brand_size=="large"?64:48;
auto *word_font=brand_size=="small"?id(alcove_font_16)->get_lv_font():brand_size=="large"?id(alcove_font_22)->get_lv_font():id(alcove_font_18)->get_lv_font();for(auto *o:{id(alcove_wordmark),id(alcove_dot)}){lv_obj_set_style_text_font(o,word_font,0);lv_obj_set_style_bg_opa(o,LV_OPA_TRANSP,0);lv_obj_set_style_text_letter_space(o,-1,0);}lv_point_t word_size;lv_text_get_size(&word_size,"alcove",word_font,-1,0,LV_COORD_MAX,LV_TEXT_FLAG_NONE);int word_width=word_size.x+2;lv_obj_set_width(id(alcove_wordmark),word_width);lv_obj_set_pos(id(alcove_wordmark),408-(word_width+6)/2,58);lv_obj_set_pos(id(alcove_dot),408-(word_width+6)/2+word_width,58);lv_obj_set_style_text_color(id(alcove_wordmark),lv_color_hex(fg),0);lv_obj_set_style_text_color(id(alcove_dot),lv_color_hex(mode=="light"?0x356B80:0xA8BFB1),0);

if(brand=="image"){
 static uint32_t cached_hash=0;static uint8_t icon_data[64*64*4];static lv_img_dsc_t icon_descriptor={};
 const char *night=branding["night_pixels"].as<const char *>();const char *pixels=mode!="light"&&night&&*night?night:branding["pixels"].as<const char *>();size_t pixel_count=pixels?strlen(pixels):0;uint32_t pixel_hash=2166136261u;for(size_t i=0;i<pixel_count;i++)pixel_hash=(pixel_hash^uint8_t(pixels[i]))*16777619u;
 if(pixel_hash!=cached_hash&&pixel_count==24576){auto nibble=[](char c){return c<='9'?c-'0':c-'a'+10;};for(int i=0;i<4096;i++){auto byte=[&](int at){return (nibble(pixels[at])<<4)|nibble(pixels[at+1]);};int color=byte(i*6)|(byte(i*6+2)<<8);icon_data[i*4]=(color&31)*255/31;icon_data[i*4+1]=((color>>5)&63)*255/63;icon_data[i*4+2]=((color>>11)&31)*255/31;icon_data[i*4+3]=byte(i*6+4);}cached_hash=pixel_hash;icon_descriptor.header.magic=LV_IMAGE_HEADER_MAGIC;icon_descriptor.header.stride=64*4;icon_descriptor.header.cf=LV_COLOR_FORMAT_ARGB8888;icon_descriptor.header.w=64;icon_descriptor.header.h=64;icon_descriptor.data_size=sizeof(icon_data);icon_descriptor.data=icon_data;lv_image_cache_drop(&icon_descriptor);}
 lv_img_set_src(id(design_logo),&icon_descriptor);lv_obj_set_style_img_recolor_opa(id(design_logo),LV_OPA_TRANSP,0);lv_img_set_zoom(id(design_logo),256*icon_size/64);lv_obj_set_pos(id(design_logo),376,40);
}else{lv_img_set_src(id(design_logo),id(icon_panels_top_left).get_lv_image_dsc());lv_img_set_zoom(id(design_logo),256*icon_size/48);lv_obj_set_pos(id(design_logo),384,48);}
lv_obj_set_style_text_font(id(design_initials),brand_size=="small"?id(design_font_26)->get_lv_font():brand_size=="large"?id(design_font_42)->get_lv_font():id(design_font_34)->get_lv_font(),0);
std::vector<JsonObject> active,readings;for(JsonObject m:d["modules"].as<JsonArray>())if(m["enabled"].as<bool>())active.push_back(m);for(JsonObject r:d["readings"].as<JsonArray>())if(r["enabled"].as<bool>())readings.push_back(r);
bool home=id(active_module).empty();JsonObject selected;for(auto m:active)if(m["id"].as<std::string>()==id(active_module))selected=m;
if(!home && id(active_module)!="settings" && selected.isNull()){id(active_module).clear();home=true;}
hide(id(design_home),home);lv_obj_clear_flag(lv_obj_get_parent(id(home_modules)),LV_OBJ_FLAG_SCROLLABLE);lv_obj_clear_flag(id(home_modules),LV_OBJ_FLAG_OVERFLOW_VISIBLE);hide(id(home_modules),!home);hide(id(empty_home),!home || !active.empty());
if(home){bool rows=layout=="large_buttons";if(rows){lv_obj_add_flag(id(home_modules),LV_OBJ_FLAG_SCROLLABLE);lv_obj_set_scroll_dir(id(home_modules),LV_DIR_VER);}else{lv_obj_clear_flag(id(home_modules),LV_OBJ_FLAG_SCROLLABLE);lv_obj_scroll_to_y(id(home_modules),0,LV_ANIM_OFF);scroll_y=0;}lv_obj_set_y(id(home_modules),id(readings_shown)==0?220:310);lv_obj_set_height(id(home_modules),id(readings_shown)==0?540:450);int count=std::min(12,int(active.size()));for(int i=0;i<count;i++){
int position=i;auto m=active[position];int x=0,y=0,w=0,h=0;
'''
for layout,counts in spec['layouts'].items():
 for count,boxes in counts.items():
  show+=f'if(layout=="{layout}" && count=={count}){{\n'
  for i,(x,y,w,h) in enumerate(boxes):show+=f'if(i=={i}){{x={x};y={y};w={w};h={h};}}\n'
  show+='}\n'
show+='''if(count>4){x=20+(layout=="tiles"?(i%2)*227:0);y=310+(layout=="tiles"?(i/2)*190:i*94);w=layout=="tiles"?213:440;h=layout=="tiles"?176:88;}x-=20;y-=310;lv_obj_set_pos(tiles[i],x,y);lv_obj_set_size(tiles[i],w,h);hide(tiles[i],false);lv_obj_set_style_bg_color(tiles[i],lv_color_hex(colors[position%4]),0);lv_obj_set_style_text_color(tiles[i],lv_color_hex(inks[position%4]),0);lv_obj_set_style_img_recolor_opa(icons[i],LV_OPA_COVER,0);lv_obj_set_style_img_recolor(icons[i],lv_color_hex(inks[position%4]),0);
std::string type=m["type"].as<std::string>();
'''
for i,(kind,icon) in enumerate([(kind,v['icon'].replace('-','_')) for kind,v in spec['module_types'].items()]):show+=('if' if i==0 else 'else if')+f'(type=="{kind}")lv_img_set_src(icons[i],id(icon_{icon}).get_lv_image_dsc());\n'
show+='''lv_obj_set_height(summaries[i],32);lv_obj_set_height(titles[i],76);lv_label_set_text(titles[i],m["label"].as<const char *>());lv_obj_set_width(titles[i],w-32);lv_obj_set_width(summaries[i],w-32);lv_obj_set_pos(icons[i],16,16);lv_obj_set_pos(titles[i],16,count>=3?52:82);lv_obj_set_pos(summaries[i],16,count>=3?132:190);
if(layout=="large_buttons"){lv_obj_set_pos(icons[i],20,27);lv_obj_set_pos(titles[i],72,8);lv_obj_set_height(titles[i],72);lv_obj_set_width(titles[i],m["summary"].as<bool>()?168:w-92);lv_obj_set_pos(summaries[i],250,30);lv_obj_set_width(summaries[i],170);lv_obj_set_height(summaries[i],28);lv_label_set_long_mode(summaries[i],LV_LABEL_LONG_DOT);lv_obj_set_style_text_align(summaries[i],LV_TEXT_ALIGN_RIGHT,0);lv_obj_set_height(titles[i],LV_SIZE_CONTENT);lv_obj_update_layout(titles[i]);{int title_h=std::min<int>(76,lv_obj_get_height(titles[i]));lv_obj_set_height(titles[i],title_h);lv_obj_set_y(titles[i],(88-title_h)/2);}}hide(summaries[i],!m["summary"].as<bool>());std::string value=id(saved_context).empty()||millis()-id(context_received)>=30000?"Offline":"Unavailable",badge;bool live=false;
if(!id(saved_context).empty() && millis()-id(context_received)<30000)json::parse_json(id(saved_context),[&](JsonObject ctx)->bool{for(JsonObject v:ctx["modules"].as<JsonArray>())if(v["id"].as<std::string>()==m["id"].as<std::string>()){value=v["value"].as<std::string>();badge=v["badge"].as<std::string>();live=v["active"].as<bool>();}return true;});lv_label_set_text(summaries[i],value.c_str());
// Tiles carry state in form as well as words: a filled chip when active, an outlined chip when idle, and a state pill.
// Rows use the same chip around a smaller circle; the pill is tiles-only because a row already ends in its summary.
bool tiled=layout=="tiles";uint32_t ink=inks[position%4];bool pale=ink==0x000000;hide(chips[i],false);hide(badges[i],!tiled||badge.empty());
lv_obj_set_style_bg_color(chips[i],lv_color_hex(0xFFFFFF),0);lv_obj_set_style_bg_opa(chips[i],live?(pale?LV_OPA_50:LV_OPA_20):LV_OPA_TRANSP,0);lv_obj_set_style_border_color(chips[i],lv_color_hex(ink),0);lv_obj_set_style_border_opa(chips[i],live?LV_OPA_TRANSP:LV_OPA_30,0);lv_obj_set_style_border_width(chips[i],2,0);
if(!tiled){lv_obj_set_pos(chips[i],14,20);lv_obj_set_size(chips[i],48,48);lv_obj_set_style_radius(chips[i],24,0);lv_obj_set_pos(icons[i],24,30);}
if(tiled){lv_obj_set_pos(chips[i],12,12);lv_obj_set_size(chips[i],52,52);lv_obj_set_style_radius(chips[i],26,0);lv_obj_set_pos(icons[i],24,24);
lv_label_set_text(badges[i],badge.c_str());lv_obj_set_style_bg_color(badges[i],lv_color_hex(0xFFFFFF),0);lv_obj_set_style_bg_opa(badges[i],pale?LV_OPA_60:LV_OPA_20,0);lv_obj_set_style_text_color(badges[i],lv_color_hex(ink),0);lv_obj_align(badges[i],LV_ALIGN_TOP_RIGHT,-14,24);
int summary_y=h-42;lv_obj_set_pos(summaries[i],16,summary_y);lv_obj_set_height(summaries[i],26);lv_label_set_long_mode(summaries[i],LV_LABEL_LONG_DOT);
lv_obj_set_height(titles[i],LV_SIZE_CONTENT);lv_obj_update_layout(titles[i]);int title_h=std::min<int>(76,lv_obj_get_height(titles[i]));lv_obj_set_height(titles[i],title_h);lv_obj_set_pos(titles[i],16,(m["summary"].as<bool>()?summary_y-4:h-16)-title_h);}}
lv_obj_update_layout(id(home_modules));lv_obj_scroll_to_y(id(home_modules),scroll_y,LV_ANIM_OFF);
for(int i=0;i<int(readings.size());i++){auto r=readings[i];int width=440/readings.size();hide(cells[i],false);lv_obj_set_pos(cells[i],20+i*width,220);lv_obj_set_size(cells[i],width,72);lv_obj_set_style_bg_opa(cells[i],LV_OPA_TRANSP,0);lv_obj_set_style_text_color(cells[i],lv_color_hex(fg),0);for(auto *o:{rlabels[i],rvalues[i],rmarkers[i]})lv_obj_set_width(o,width-4);lv_label_set_text(rlabels[i],r["label"].as<const char *>());std::string value="--",marker="Unavailable";bool stale=false;
if(!id(saved_context).empty() && millis()-id(context_received)<30000)json::parse_json(id(saved_context),[&](JsonObject ctx)->bool{for(JsonObject v:ctx["readings"].as<JsonArray>())if(v["id"].as<std::string>()==r["id"].as<std::string>()){value=v["value"].as<std::string>();stale=v["stale"].as<bool>();marker=stale?"Old data":v["available"].as<bool>()?"":"Unavailable";}return true;});if(id(saved_context).empty()||millis()-id(context_received)>=30000)marker="Offline";lv_label_set_long_mode(rvalues[i],LV_LABEL_LONG_DOT);lv_label_set_text(rvalues[i],value.c_str());lv_label_set_text(rmarkers[i],marker.c_str());lv_obj_set_style_border_width(cells[i],0,0);}
}else if(id(active_module)=="settings"){hide(id(settings_note),false);}else if(!selected.isNull()){
hide(id(module_detail_title),false);lv_label_set_long_mode(id(module_detail_title),LV_LABEL_LONG_DOT);lv_label_set_text(id(module_detail_title),selected["label"].as<const char *>());
if(selected["type"].as<std::string>()=="lighting"){for(JsonObject s:d["slots"].as<JsonArray>()){std::string slot=s["id"].as<std::string>();bool member=false;for(JsonVariant v:selected["slots"].as<JsonArray>())if(v.as<std::string>()==slot)member=true;if(member && s["enabled"].as<bool>()){auto *card=slot=="bed"?id(bed_card):id(hall_card);hide(card,false);}}}else{hide(id(module_detail_value),false);std::string value=id(saved_context).empty()||millis()-id(context_received)>=30000?"Offline":"Unavailable";if(!id(saved_context).empty() && millis()-id(context_received)<30000)json::parse_json(id(saved_context),[&](JsonObject ctx)->bool{for(JsonObject v:ctx["modules"].as<JsonArray>())if(v["id"].as<std::string>()==selected["id"].as<std::string>())value=v["value"].as<std::string>();return true;});lv_label_set_text(id(module_detail_value),value.c_str());}}
return true;});'''
# Declaring a rotation makes LVGL keep a rotation buffer; it adds no drawing work while unflipped.
c['lvgl'].update(id='alcove_lvgl',rotation=0)
flip='''auto &rotation_store=alcove_display::DesignStore::instance();const std::string &saved=id(saved_design);int degrees=rotation_store.rotation();if(!rotation_store.recovery&&!saved.empty()){degrees=saved.find("\\"flip_display\\":true")!=std::string::npos?180:saved.find("\\"rotation\\":90")!=std::string::npos?90:saved.find("\\"rotation\\":270")!=std::string::npos?270:0;rotation_store.remember_rotation(degrees);}degrees=(degrees+rotation_store.factory_rotation())%360;alcove_display::EdgeSwipe::instance().set_rotation(degrees);auto rotation=static_cast<display::DisplayRotation>(degrees);if(id(alcove_lvgl).get_rotation()!=rotation)id(alcove_lvgl).set_rotation(rotation);'''
# With no recent word from Home Assistant, say so instead of leaving an old time on screen.
connection='''if(!id(saved_context).empty()&&millis()-id(context_received)<30000)return;lv_label_set_text(id(design_clock),"--:--");lv_label_set_text(id(design_date),id(saved_context).empty()?"Connecting to Home Assistant":"Offline. Check Wi-Fi in Settings");'''
c['script']=[{'id':'render_design','then':[{'lambda':Lambda(flip)},{'lambda':Lambda(connection)},{'lambda':Lambda(show)}]}]
# Establish exclusive module roots before individual renderers populate their controls.
c['script'][0]['then'].insert(0,{'lambda':Lambda('std::string kind;json::parse_json(id(saved_design),[&](JsonObject d)->bool{for(JsonObject m:d["modules"].as<JsonArray>())if(m["id"].as<std::string>()==id(active_module)&&m["enabled"].as<bool>())kind=m["type"].as<std::string>();return true;});alcove_display::module_visibility(kind.c_str(),id(climate_more),id(climate_controls_layer),id(climate_options_layer),id(extra_layer));')})

c['esphome']['on_boot']['then'].append({'script.execute':'render_design'})
validate='''id(design_accepted)=false;struct DesignVerdict{const std::string &p;~DesignVerdict(){if(!id(design_accepted))id(design_ack)=alcove_display::design_rejection(p);}} design_verdict{payload};if(payload.size()>65536)return;
json::parse_json(payload,[&](JsonObject root)->bool{
if(!root["v"].is<int>() || root["v"].as<int>()!=6 || !root["revision"].is<const char *>() || !root["token"].is<const char *>())return false;
std::string revision=root["revision"].as<std::string>(),token=root["token"].as<std::string>();auto hex_id=[](const std::string &s){if(s.size()!=32)return false;for(char c:s)if(!((c>='0'&&c<='9')||(c>='a'&&c<='f')))return false;return true;};if(!hex_id(revision)||!hex_id(token))return false;
auto text=[](const std::string &s,size_t limit,bool blank){if(s.size()>limit || (!blank && s.find_first_not_of(" ")==std::string::npos))return false;for(unsigned char c:s)if(c<32)return false;return true;};
auto d=root["design"].as<JsonObject>();if(d.size()!=11u+d.containsKey("behavior")+d.containsKey("flip_display")+d.containsKey("rotation")+d.containsKey("text_size") || (d.containsKey("text_size")&&d["text_size"].as<std::string>()!="large"&&d["text_size"].as<std::string>()!="standard") || !d["schema"].is<int>() || d["schema"].as<int>()!=2 || d["model"].as<std::string>()!="bedroom_p4" || d["orientation"].as<std::string>()!="portrait" || !d["room_name"].is<const char *>() || !text(d["room_name"].as<std::string>(),48,false))return false;
if(d.containsKey("flip_display")&&!d["flip_display"].is<bool>())return false;
if(d.containsKey("rotation")){if(!d["rotation"].is<int>())return false;int turn=d["rotation"].as<int>();if((turn!=0&&turn!=90&&turn!=270)||(turn!=0&&d["model"].as<std::string>()=="bedroom_p4"))return false;}
if(d.containsKey("behavior")){auto b=d["behavior"].as<JsonObject>();const bool evening=b.containsKey("evening_enabled");if(evening!=b.containsKey("evening_brightness"))return false;if(evening&&(!b["evening_enabled"].is<bool>()||!b["evening_brightness"].is<int>()||b["evening_brightness"].as<int>()<1||b["evening_brightness"].as<int>()>100))return false;if(b.size()!=6u+b.containsKey("home_after_s")+(evening?2u:0u)||!b["night_enabled"].is<bool>())return false;if(b.containsKey("home_after_s")&&(!b["home_after_s"].is<int>()||b["home_after_s"].as<int>()<0||b["home_after_s"].as<int>()>3600))return false;for(const char *key:{"dim_after_s","dim_brightness","night_start","night_end","night_brightness"}){if(!b[key].is<int>())return false;int v=b[key].as<int>();int maximum=std::string(key)=="dim_after_s"?3600:(std::string(key)=="night_start"||std::string(key)=="night_end")?1439:100;if(v<0||v>maximum||(std::string(key)=="dim_brightness"&&v==0))return false;}if(b["night_start"].as<int>()==b["night_end"].as<int>())return false;}
std::string palette=d["palette"].as<std::string>(),mode=d["mode"].as<std::string>(),layout=d["layout"].as<std::string>();if((palette!="coastal"&&palette!="sunset"&&palette!="heritage"&&palette!="botanical")||(mode!="light"&&mode!="dark"&&mode!="night")||(layout!="tiles"&&layout!="large_buttons"))return false;
auto slots=d["slots"].as<JsonArray>();if(!d["slots"].is<JsonArray>()||slots.size()>24)return false;std::vector<std::string> slotids;for(JsonObject s:slots){std::string sid=s["id"].as<std::string>();bool valid_id=sid=="bed"||sid=="hall";if(sid.size()>5&&sid.size()<=24&&sid.substr(0,5)=="room_"){valid_id=true;for(size_t i=5;i<sid.size();i++)if(!((sid[i]>='a'&&sid[i]<='z')||(sid[i]>='0'&&sid[i]<='9')))valid_id=false;}if(s.size()!=3||!valid_id||std::find(slotids.begin(),slotids.end(),sid)!=slotids.end()||!s["enabled"].is<bool>()||!s["label"].is<const char *>()||!text(s["label"].as<std::string>(),48,true))return false;slotids.push_back(sid);}
auto branding=d["branding"].as<JsonObject>();std::string kind=branding["kind"].as<std::string>(),size=branding["size"].as<std::string>(),initials=branding["initials"].as<std::string>();if((branding.size()!=3&&branding.size()!=5) || (kind!="neutral"&&kind!="initials"&&kind!="none"&&kind!="image") || (size!="small"&&size!="medium"&&size!="large") || !text(initials,12,kind!="initials"))return false;int chars=0;for(unsigned char c:initials)if((c&0xc0)!=0x80)chars++;if(chars>3)return false;auto pixels_valid=[](const std::string &pixels,bool required){if(pixels.empty())return !required;if(pixels.size()!=24576)return false;for(char c:pixels)if(!((c>='0'&&c<='9')||(c>='a'&&c<='f')))return false;return true;};if(kind=="image"&&!branding["pixels"].is<const char *>())return false;for(const char *field:{"pixels","night_pixels"})if(branding.containsKey(field)&&(!branding[field].is<const char *>()||!pixels_valid(branding[field].as<std::string>(),kind=="image"&&std::string(field)=="pixels")))return false;
auto readings=d["readings"].as<JsonArray>();if(!d["readings"].is<JsonArray>()||readings.size()>4)return false;std::vector<std::string> rid;for(JsonObject r:readings){std::string id=r["id"].as<std::string>();if(r.size()!=3 || (id!="outside"&&id!="room"&&id!="humidity"&&id!="air") || !r["enabled"].is<bool>() || !r["label"].is<const char *>() || !text(r["label"].as<std::string>(),16,false) || std::find(rid.begin(),rid.end(),id)!=rid.end())return false;rid.push_back(id);}
auto modules=d["modules"].as<JsonArray>();if(!d["modules"].is<JsonArray>()||modules.size()>12)return false;int enabled_tiles=0;for(JsonObject m:modules)if(m["enabled"].as<bool>())enabled_tiles++;if(layout=="tiles"&&enabled_tiles>4)return false;std::vector<std::string> ids;for(JsonObject m:modules){std::string id=m["id"].as<std::string>(),type=m["type"].as<std::string>();if(m.size()!=6 || id.empty() || id.size()>32 || id=="settings" || id=="home" || (type!="lighting"&&type!="climate"&&type!="music"&&type!="weather") || !m["enabled"].is<bool>() || !m["summary"].is<bool>() || !m["label"].is<const char *>() || !text(m["label"].as<std::string>(),48,false) || std::find(ids.begin(),ids.end(),id)!=ids.end())return false;for(size_t i=0;i<id.size();i++){char c=id[i];if(!((c>='a'&&c<='z')||(i>0&&((c>='0'&&c<='9')||c=='_'||c=='-'))))return false;}ids.push_back(id);auto members=m["slots"].as<JsonArray>();if(!m["slots"].is<JsonArray>() || members.size()>24 || (type!="lighting"&&!members.isNull()&&members.size()!=0))return false;std::vector<std::string> seen;for(JsonVariant v:members){std::string slot=v.as<std::string>();if((std::find(slotids.begin(),slotids.end(),slot)==slotids.end())||std::find(seen.begin(),seen.end(),slot)!=seen.end())return false;seen.push_back(slot);}}
std::string incoming;incoming.reserve(measureJson(d));serializeJson(d,incoming);if(!alcove_display::DesignStore::instance().save(incoming))return false;id(saved_design)=std::move(incoming);id(render_design).execute();alcove_display::DesignStore::instance().rendered(millis());id(design_ack)=std::string(json::build_json([&](JsonObject out){out["v"]=6;out["revision"]=revision;out["token"]=token;out["status"]="applied";}));id(design_accepted)=true;return true;});'''
c['api']['actions'].append({'action':'controller_design_v6','variables':{'payload':'string'},'then':[{'lambda':Lambda(validate)},{'if':{'condition':{'lambda':Lambda('return !id(design_ack).empty();')},'then':[{'homeassistant.event':{'event':'esphome.controller_design_ack_v6','data':{'payload':Lambda('return id(design_ack);')}}}]}}]})
c['api']['actions'].append({'action':'controller_context_v2','variables':{'payload':'string'},'then':[{'lambda':Lambda('''if(payload.size()>16384)return;bool valid=false;json::parse_json(payload,[&](JsonObject x)->bool{valid=x["v"].as<int>()==2&&x["modules"].is<JsonArray>()&&x["readings"].is<JsonArray>();return valid;});if(valid){id(control_token).clear();json::parse_json(payload,[&](JsonObject x)->bool{id(control_token)=x["token"].as<std::string>();return true;});id(saved_context)=payload;id(context_received)=millis();id(render_design).execute();}''')}]})
c.setdefault('interval',[]).append({'interval':'5s','then':[{'script.execute':'render_design'}]})
from module_controls import augment
augment(c,Lambda,spec)
from extra_modules import augment as augment_extra
# Extend the type whitelist from the same catalog used by the editor.
action=next(a for a in c['api']['actions'] if a['action'].startswith('controller_design_'))
source=str(action['then'][0]['lambda'])
source=source.replace('(type!="lighting"&&type!="climate"&&type!="music"&&type!="weather")','('+ '&&'.join('type!="'+kind+'"' for kind in spec['module_types'])+')')
action['then'][0]['lambda']=Lambda(source)
augment_extra(c,Lambda,spec)
# Context is bounded separately because multiple climate devices carry capability lists.
context_action=next(a for a in c['api']['actions'] if a['action']=='controller_context_v2')
context_action['then'][0]['lambda']=Lambda(str(context_action['then'][0]['lambda']).replace('payload.size()>16384','payload.size()>131072'))
from navigation import augment as augment_navigation
augment_navigation(c,Lambda,display_profile)
from settings import augment as augment_settings
augment_settings(c,Lambda,spec)
from network_settings import augment as augment_network
augment_network(c,Lambda,spec,display_profile)
from button_styles import augment as augment_buttons
augment_buttons(c,Lambda)
from lighting_pages import augment as augment_lighting_pages
augment_lighting_pages(c,Lambda,spec)
from idle_dimming import augment as augment_idle
augment_idle(c,Lambda)
from screen_controls import augment as augment_screen
augment_screen(c,Lambda)
from settings_drawer import augment as augment_drawer
augment_drawer(c,Lambda,spec,display_profile)
if display_profile is not None:
 from responsive_layout import augment as augment_responsive
 augment_responsive(c,Lambda,display_profile)
 from bounded_controls import augment as augment_bounded
 augment_bounded(c,Lambda)
else:
 for item in c['lvgl']['widgets']:
  node=next(iter(item.values()))
  if node.get('id') in ('climate_controls_layer','climate_options_layer','extra_layer'):node['scrollable']=False
from page_layout import PAGE_HEIGHT
from environment_pages import augment as augment_environment
augment_environment(c,Lambda,PAGE_HEIGHT['square' if display_profile else 'portrait'])
from rows_home import augment as augment_rows
augment_rows(c,Lambda,display_profile.height if display_profile else 800)
from room_scenes import augment as augment_room_scenes
augment_room_scenes(c,Lambda)
from climate_batch import augment as augment_climate_batch
augment_climate_batch(c,Lambda)
from stable_updates import augment as augment_stable
augment_stable(c,Lambda,bool(display_profile and display_profile.height==480))
from interaction_performance import augment as augment_performance
augment_performance(c,Lambda)
if display_profile is None:
 from compact_header import augment as augment_compact_header
 augment_compact_header(c,Lambda)
from climate_layout import augment as augment_climate_layout
augment_climate_layout(c,Lambda,bool(display_profile))
from polish import augment as augment_polish
augment_polish(c,Lambda,spec,display_profile)
from reading_band import augment as augment_reading_band
augment_reading_band(c,Lambda)
from timer_alert import augment as augment_timer_alert
augment_timer_alert(c,Lambda,spec,display_profile)
from page_layout import augment as augment_page_layout
augment_page_layout(c,Lambda,display_profile)
from text_size import augment as augment_text_size
augment_text_size(c,Lambda)
# Large images travel as bounded chunks, then use the same validator and acknowledgment.
from copy import deepcopy
c['esphome']['includes'] += [str(HERE/'design_transfer.h'),str(HERE/'design_verdict.h')]
chunk=deepcopy(next(a for a in c['api']['actions'] if a['action']=='controller_design_v6'))
original=str(chunk['then'][0]['lambda'])
chunk['action']='controller_design_chunk_v6'
chunk['then'][0]['lambda']=Lambda('id(design_accepted)=false;id(design_ack).clear();if(payload.size()>12000)return;std::string complete;\njson::parse_json(payload,[&](JsonObject part)->bool{if(!part["offset"].is<int>()||!part["total"].is<int>()||!part["transfer"].is<const char *>()||!part["data"].is<const char *>())return false;return alcove_display::DesignTransfer::instance().append(part["transfer"].as<std::string>(),part["offset"].as<int>(),part["total"].as<int>(),part["data"].as<std::string>(),millis(),complete);});\nif(complete.empty())return;{std::string payload=std::move(complete);\n'+original+'}')
c['api']['actions'].append(chunk)
validator=str(next(a for a in c['api']['actions'] if a['action']=='controller_design_v6')['then'][0]['lambda'])
restore='std::string cached=alcove_display::DesignStore::instance().load();if(!cached.empty()){std::string upgraded;json::parse_json(cached,[&](JsonObject d)->bool{int enabled=0;for(JsonObject m:d[\"modules\"].as<JsonArray>())if(m[\"enabled\"].as<bool>())enabled++;if(d[\"layout\"].as<std::string>()==\"tiles\"&&enabled>4){d[\"layout\"]=\"large_buttons\";serializeJson(d,upgraded);}return true;});if(!upgraded.empty())cached=upgraded;std::string payload="{\\"v\\":6,\\"revision\\":\\"00000000000000000000000000000000\\",\\"token\\":\\"00000000000000000000000000000000\\",\\"design\\":"+cached+"}";'+validator+'}'
c['esphome']['on_boot']['then'].insert(1,{'lambda':Lambda(restore)})
text='# ISOLATED MODULE DESIGNER TEST: synthetic credentials; no OTA.\n'+yaml.dump(c,Dumper=Dumper,sort_keys=False,allow_unicode=True)
if globals().get('WRITE_OUTPUT',True):
 for ext in ('yaml','txt'):(HERE/f'bedroom-designer.{ext}').write_text(text)
