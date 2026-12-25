"""Portrait module pages use one compact title bar instead of the home header.

Home keeps the full clock/date/room header. Module pages show the module title,
the display's room name and a small clock in a 104 px bar, and every content
layer moves up by the space that frees, keeping its original bottom edge.
"""

# Base (home) geometry from build_design.py; restored on every home render so
# switching between Rows and Tiles never leaves the compact sizes behind.
HOME = {'clock': (20, 28, 300, 64), 'date': (20, 100, 350, 30), 'room': (20, 152, 356, 64),
        'settings': (396, 146, 64, 64), 'initials': (376, 40, 64, 64)}
# Content roots and their original top/bottom edges on portrait module pages.
LIFT = 156
STATIC = {'lighting_list': (282, 682), 'climate_controls_layer': (250, 744),
          'climate_options_layer': (250, 744), 'module_detail_value': (310, 530)}


def augment(c, Lambda):
    rect = lambda name, box: 'rect(id(%s),%d,%d,%d,%d);' % ((name,) + box)
    restore = ''.join(rect('design_' + key, HOME[key]) for key in ('clock', 'date', 'room', 'settings', 'initials'))
    lift = ''.join(rect(name, (20, top - LIFT, 440, bottom - (top - LIFT))) for name, (top, bottom) in STATIC.items())
    code = r'''
auto rect=[](lv_obj_t *o,int x,int y,int w,int h){lv_obj_set_pos(o,x,y);lv_obj_set_size(o,w,h);};
bool home=id(active_module).empty();bool rows=false;
alcove_display::DesignCache::instance().parse(id(saved_design),[&](JsonObject d)->bool{rows=d["layout"].as<std::string>()=="large_buttons";return true;});
lv_color_t room_color=lv_obj_get_style_text_color(id(design_date),LV_PART_MAIN);
if(home){lv_label_set_long_mode(id(design_room),LV_LABEL_LONG_WRAP);if(rows)return;RESTORE
 lv_obj_set_style_text_font(id(design_clock),id(design_font_52)->get_lv_font(),0);lv_obj_set_style_text_align(id(design_clock),LV_TEXT_ALIGN_LEFT,0);
 lv_obj_set_style_text_font(id(design_date),id(design_font_18)->get_lv_font(),0);lv_obj_set_style_text_font(id(design_room),id(design_font_26)->get_lv_font(),0);return;}
// Title bar: module title, the display's room name beneath it, and a small clock beside the gear.
rect(id(module_detail_title),20,22,272,48);lv_obj_set_style_text_font(id(module_detail_title),id(design_font_34)->get_lv_font(),0);lv_label_set_long_mode(id(module_detail_title),LV_LABEL_LONG_DOT);
rect(id(design_room),20,72,272,28);lv_obj_set_style_text_font(id(design_room),id(design_font_18)->get_lv_font(),0);lv_label_set_long_mode(id(design_room),LV_LABEL_LONG_DOT);lv_obj_set_style_text_color(id(design_room),room_color,0);
rect(id(design_clock),296,38,92,30);lv_obj_set_style_text_font(id(design_clock),id(design_font_22)->get_lv_font(),0);lv_obj_set_style_text_align(id(design_clock),LV_TEXT_ALIGN_RIGHT,0);lv_obj_set_style_text_color(id(design_clock),room_color,0);
rect(id(design_settings),396,20,64,64);
lv_obj_clear_flag(id(design_clock),LV_OBJ_FLAG_HIDDEN);
LIFT
// Extra modules set their own top each render (282, or 250 for music); lift it by the same amount.
lv_obj_set_height(id(extra_layer),434+EXTRA_LIFT);if(lv_obj_get_y(id(extra_layer))>200)lv_obj_set_y(id(extra_layer),lv_obj_get_y(id(extra_layer))-EXTRA_LIFT);
'''.replace('RESTORE', restore).replace('LIFT\n', lift + '\n').replace('EXTRA_LIFT', str(LIFT))
    render = next(s for s in c['script'] if s['id'] == 'render_design')
    render['then'].append({'lambda': Lambda(code)})
