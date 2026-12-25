"""Keep input geometry and scroll offsets stable throughout a state refresh."""
from pathlib import Path

def augment(c,Lambda,square):
 c['esphome']['includes'].append(str(Path(__file__).with_name('scroll_memory.h')))
 # One owner sets the compact dial geometry; the state renderer must never resize it.
 def rewrite(value):
  if isinstance(value,dict):
   for k,v in value.items():
    if isinstance(v,Lambda):
     t=str(v).replace('lv_obj_add_flag(id(home_modules),LV_OBJ_FLAG_SCROLLABLE);','lv_obj_clear_flag(id(home_modules),LV_OBJ_FLAG_SCROLLABLE);').replace('lv_obj_clear_flag(lv_obj_get_parent(id(home_modules)),LV_OBJ_FLAG_SCROLLABLE);','lv_obj_clear_flag(lv_screen_active(),LV_OBJ_FLAG_SCROLLABLE);')
     if square and 'int arc_size=multiple_rooms?220:260' in t:
      a=t.index('int arc_size=multiple_rooms?220:260');b=t.index('for(auto *o:{id(climate_room),',a);t=t[:a]+t[b:]
     value[k]=Lambda(t)
    else:rewrite(v)
  elif isinstance(value,list):
   for v in value:rewrite(v)
 rewrite(c)
 send=next(s for s in c['script'] if s['id']=='send_module_command')
 def complete(value):
  if isinstance(value,dict):
   for k,v in value.items():
    if k=='script.execute' and v=='render_module_controls':value[k]='render_design'
    else:complete(v)
  elif isinstance(value,list):
   for v in value:complete(v)
 complete(send)
 render=next(s for s in c['script'] if s['id']=='render_design')
 before='auto &scroll=alcove_display::ScrollMemory::instance();scroll.before(id(home_surface),"home");scroll.before(id(lighting_list),"lights:"+id(active_module)+":"+id(lighting_scene_room));scroll.before(id(extra_layer),"extra:"+id(active_module)+":"+id(extra_selected));'
 after='auto &scroll=alcove_display::ScrollMemory::instance();scroll.after(id(home_surface),"home");scroll.after(id(lighting_list),"lights:"+id(active_module)+":"+id(lighting_scene_room));scroll.after(id(extra_layer),"extra:"+id(active_module)+":"+id(extra_selected));for(auto *o:{id(home_surface),id(home_modules),id(lighting_list),id(extra_layer)})lv_obj_clear_flag(o,LV_OBJ_FLAG_SCROLL_ELASTIC);'
 render['then'].insert(0,{'lambda':Lambda(before)})
 render['then'].append({'lambda':Lambda(after)})
