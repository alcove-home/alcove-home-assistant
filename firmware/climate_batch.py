"""Immediate local setpoint editing; send the last edit after600ms without blocking taps."""
from pathlib import Path

def augment(c,Lambda):
 c['esphome']['includes'].append(str(Path(__file__).with_name('climate_draft.h')))
 def walk(items):
  for item in items:
   n=next(iter(item.values()));yield n;yield from walk(n.get('widgets',[]))
 nodes={n['id']:n for n in walk(c['lvgl']['widgets']) if 'id' in n}
 for name in ('climate_minus','climate_plus','thermostat_arc'):
  def queue(value):
   if isinstance(value,dict):
    for k,v in value.items():
     if k=='script.execute' and v=='send_module_command':value[k]='queue_climate_change'
     else:queue(v)
   elif isinstance(value,list):
    for v in value:queue(v)
  queue(nodes[name])
 c['script'].append({'id':'queue_climate_change','then':[{'lambda':Lambda('alcove_display::ClimateDraft::instance().set(id(active_module),id(control_target),id(control_action),std::max(id(climate_minimum),std::min(id(climate_maximum),float(atof(id(control_value).c_str())))),millis());id(control_message).clear();')},{'script.execute':'render_design'}]})
 render=next(s for s in c['script'] if s['id']=='render_module_controls')
 t=str(render['then'][0]['lambda'])
 t=t.replace('id(climate_selected_value)=t[key].as<float>();','id(climate_selected_value)=alcove_display::ClimateDraft::instance().value(id(active_module),id(control_target),range?(id(climate_upper)?"high":"low"):"temperature",t[key].as<float>());')
 t=t.replace('&&bounds&&has_value&&!busy','&&bounds&&has_value')
 t=t.replace('id(climate_low)=t["low"].as<float>();','id(climate_low)=alcove_display::ClimateDraft::instance().value(id(active_module),id(control_target),"low",t["low"].as<float>());').replace('id(climate_high)=t["high"].as<float>();','id(climate_high)=alcove_display::ClimateDraft::instance().value(id(active_module),id(control_target),"high",t["high"].as<float>());')
 t=t.replace('value-step>t["low"].as<float>()','value-step>id(climate_low)').replace('value+step<t["high"].as<float>()','value+step<id(climate_high)')
 render['then'][0]['lambda']=Lambda(t)
 send=next(s for s in c['script'] if s['id']=='send_module_command');send['then'].insert(0,{'lambda':Lambda('if(id(control_action)!="temperature"&&id(control_action)!="low"&&id(control_action)!="high")alcove_display::ClimateDraft::instance().discard(id(active_module),id(control_target));')})
 c['globals'] += [{'id':n,'type':'std::string','initial_value':'""'} for n in ('climate_draft_revision','climate_draft_token')]
 # Use captured module/target IDs, so navigating while editing cannot route to another thermostat.
 code='''id(module_payload).clear();if(id(control_waiting)||id(control_token).empty()||uint32_t(millis()-id(context_received))>=30000)return;auto &queue=alcove_display::ClimateDraft::instance();auto *edit=queue.ready(millis());if(!edit)return;id(control_waiting)=true;id(control_started)=millis();id(control_seq)=++id(seq);id(control_message).clear();id(module_payload)=std::string(json::build_json([&](JsonObject out){out["v"]=2;out["token"]=id(control_token);out["module"]=edit->module;out["target"]=edit->target;out["action"]=edit->action;out["value"]=edit->value;out["session"]=id(boot_session);out["seq"]=id(control_seq);}));queue.sent(edit,id(control_seq),millis());'''
 c['script'].append({'id':'send_climate_draft','then':[{'lambda':Lambda(code)},{'if':{'condition':{'lambda':Lambda('return !id(module_payload).empty();')},'then':[{'homeassistant.event':{'event':'esphome.controller_command_v1','data':{'payload':Lambda('return id(module_payload);')}}},{'script.execute':'render_design'}]}}]})
 context=next(a for a in c['api']['actions'] if a['action']=='controller_context_v2')
 context['then'].append({'lambda':Lambda('if(payload!=id(saved_context))return;json::parse_json(id(saved_context),[&](JsonObject ctx)->bool{std::string token=ctx["token"].as<std::string>();if(token!=id(climate_draft_token)){alcove_display::ClimateDraft::instance().clear();id(control_waiting)=false;id(climate_draft_token)=token;}auto r=ctx["result"].as<JsonObject>();if(ctx["v"].as<int>()==2&&r["session"].as<std::string>()==id(boot_session)){auto status=r["status"].as<std::string>();alcove_display::ClimateDraft::instance().result(r["seq"].as<uint32_t>(),status);if(r["seq"].as<uint32_t>()==id(control_seq)&&id(control_seq)>0){id(control_waiting)=status=="pending";if(status=="failed")id(control_message)="Could not apply. Try again.";else if(status=="not_confirmed")id(control_message)="Not confirmed. Try again.";}}return true;});')})
 c['interval'].append({'interval':'100ms','then':[{'lambda':Lambda('auto &queue=alcove_display::ClimateDraft::instance();queue.expire(millis());if(id(control_waiting)&&uint32_t(millis()-id(control_started))>15000){queue.result(id(control_seq),"not_confirmed");id(control_waiting)=false;id(control_message)="Not confirmed. Try again.";id(render_dirty)=true;}if(!id(control_waiting)&&queue.ready(millis()))id(send_climate_draft).execute();')}]})
 for action in c['api']['actions']:
  if action['action']=='controller_design_v6':
   for step in action['then']:
    if 'lambda' in step:step['lambda']=Lambda(str(step['lambda']).replace('id(saved_design)=std::move(incoming);','if(id(climate_draft_revision)!=revision){alcove_display::ClimateDraft::instance().clear();id(climate_draft_revision)=revision;}id(saved_design)=std::move(incoming);'))
