"""Large text: one size up for words, using fonts already on the display. Big numerals keep their size."""


def augment(c, Lambda):
    code = r'''
bool large=false;
alcove_display::DesignCache::instance().parse(id(saved_design),[&](JsonObject d)->bool{large=d["text_size"].as<std::string>()=="large";return true;});
static std::map<lv_obj_t*,std::pair<const lv_font_t*,const lv_font_t*>> changed;
if(!large&&changed.empty())return;
const std::pair<const lv_font_t*,const lv_font_t*> sizes[]={
 {id(design_font_16)->get_lv_font(),id(design_font_18)->get_lv_font()},{id(design_font_18)->get_lv_font(),id(design_font_22)->get_lv_font()},
 {id(design_font_20)->get_lv_font(),id(design_font_22)->get_lv_font()},{id(design_font_22)->get_lv_font(),id(design_font_26)->get_lv_font()},
 {id(design_semi_18)->get_lv_font(),id(design_semi_22)->get_lv_font()},{id(design_semi_22)->get_lv_font(),id(design_semi_26)->get_lv_font()},
 {id(design_semi_26)->get_lv_font(),id(design_semi_30)->get_lv_font()}};
auto *setup=alcove_setup::UI::instance().overlay;
std::function<void(lv_obj_t*)> visit=[&](lv_obj_t *parent){for(uint32_t k=0;k<lv_obj_get_child_count(parent);k++){lv_obj_t *o=lv_obj_get_child(parent,k);
 if(o==setup||o==id(ambient_layer))continue;
 if(lv_obj_check_type(o,&lv_label_class)){
  const lv_font_t *now=lv_obj_get_style_text_font(o,LV_PART_MAIN),*bigger=nullptr;auto at=changed.find(o);
  if(!large){if(at!=changed.end()&&now==at->second.second)lv_obj_set_style_text_font(o,at->second.first,0);}
  else if(at!=changed.end()&&now==at->second.second)bigger=now;
  else{for(auto &size:sizes)if(now==size.first){bigger=size.second;changed[o]={now,bigger};lv_obj_set_style_text_font(o,bigger,0);break;}}
  // A page may set a fixed height for the smaller size on every render.
  if(bigger){int height=lv_obj_get_style_height(o,LV_PART_MAIN),line=lv_font_get_line_height(bigger);if(!LV_COORD_IS_SPEC(height)&&height>0&&height<line)lv_obj_set_height(o,line);}
 }
 visit(o);}};
visit(lv_screen_active());
if(!large)changed.clear();'''
    c['esphome']['includes'].append('<map>')
    c['script'].append({'id': 'apply_text_size', 'then': [{'lambda': Lambda(code)}]})
    for script in c['script']:
        if script['id'] in ('render_design', 'render_module_controls', 'render_extra_modules'):
            script['then'].append({'script.execute': 'apply_text_size'})
