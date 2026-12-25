"""Share parsed design state and defer redundant redraws until input is idle."""
from pathlib import Path

def augment(c,Lambda):
 c['esphome']['includes'].append(str(Path(__file__).with_name('design_cache.h')))
 c['globals'] += [{'id':'render_dirty','type':'bool','initial_value':'false'},{'id':'input_active','type':'bool','initial_value':'false'}]
 def rewrite(value):
  if isinstance(value,dict):
   for key,v in value.items():
    if isinstance(v,Lambda):
     text=str(v).replace('json::parse_json(id(saved_design),','alcove_display::DesignCache::instance().parse(id(saved_design),')
     text=text.replace('json::parse_json(id(saved_context),','alcove_display::ContextCache::instance().parse(id(saved_context),')
     text=text.replace('id(saved_context)=','alcove_display::ContextCache::instance().invalidate();id(saved_context)=')
     text=text.replace('id(saved_design)=','alcove_display::DesignCache::instance().invalidate();id(saved_design)=')
     value[key]=Lambda(text)
    else:rewrite(v)
  elif isinstance(value,list):
   for v in value:rewrite(v)
 rewrite(c)
 # A sync sends one frame per room plus one context frame. Render that burst once.
 for action in c['api']['actions']:
  if action['action'] in ('controller_frame_v1','controller_context_v2'):
   def defer(value):
    if isinstance(value,dict):
     for key,v in list(value.items()):
      if key=='script.execute' and v=='render_design':value.clear();value['lambda']=Lambda('id(render_dirty)=true;');break
      if isinstance(v,Lambda):value[key]=Lambda(str(v).replace('id(render_design).execute();','id(render_dirty)=true;'))
      else:defer(v)
    elif isinstance(value,list):
     for v in value:defer(v)
   defer(action['then'])
 for interval in c.get('interval',[]):
  if interval.get('interval')=='5s':interval['then']=[{'lambda':Lambda('id(render_dirty)=true;')}]
 c['touchscreen'][0].setdefault('on_touch',[]).insert(0,{'lambda':Lambda('id(input_active)=true;')})
 c['touchscreen'][0].setdefault('on_release',[]).append({'lambda':Lambda('id(input_active)=false;')})
 c.setdefault('interval',[]).append({'interval':'50ms','then':[{'lambda':Lambda('''if(!id(render_dirty)||id(input_active)||id(motion_busy))return;for(auto *o:{id(home_modules),id(home_surface),id(lighting_list),id(extra_layer)})if(lv_obj_is_scrolling(o))return;id(render_dirty)=false;id(render_design).execute();''')}]})
 # A single short incoming transition avoids two full-screen slides and a long input shield.
 for script in c['script']:
  if script['id'] in ('navigate_design','square_options_page'):
   steps=script['then'][0]['if']['then'];steps[:]=[s for s in steps if not ('if' in s and any(x.get('script.execute',{}).get('entering') is False for x in s['if'].get('then',[]) if isinstance(x.get('script.execute'),dict)))]
   for step in steps:
    if 'if' in step:
     for action in step['if'].get('then',[]):
      if action.get('delay')=='350ms':action['delay']='150ms'
  if script['id']=='animate_design':
   for step in script['then']:
    if 'lambda' in step:
     t=str(step['lambda']).replace('entering?500:0','entering?28:0').replace('entering?0:-500','0').replace('entering?260:180','140').replace('std::min<uint32_t>(index++,6)*15','0')
     t=t.replace('if(w==id(home_modules)){for(uint32_t i=0;i<lv_obj_get_child_count(w);i++)animate(lv_obj_get_child(w,i));}else animate(w);','animate(w);')
     step['lambda']=Lambda(t)
