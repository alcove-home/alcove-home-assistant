"""Bounded read-only HA summaries for modules/readings; no entity IDs on wire."""
import math
from datetime import datetime,timezone
from .controls import binding,descriptors
from .modules import friendly, module_state, needs_attention, readable_state
from .environment import condition
from .rooms import room_state

def degrees(value):
 if type(value) not in (int,float):return ''
 return f'{round(value)}°'

def reading_value(state):
 """A reading as it fits one column of the display: 74°, 55%, 12. Words pass through as they are."""
 if state is None:return readable_state(state)
 attrs=getattr(state,'attributes',None) or {}
 if str(getattr(state,'entity_id','')).startswith('weather.') and type(attrs.get('temperature')) in (int,float):
  return f"{round(attrs['temperature'])}°"
 try:number=float(state.state)
 except (TypeError,ValueError):return readable_state(state)
 if not math.isfinite(number):return readable_state(state)
 unit=str(attrs.get('unit_of_measurement') or '')
 if unit in ('°F','°C','°'):return f'{round(number)}°'
 if unit=='%':return f'{round(number)}%'
 value=f'{round(number)}' if abs(number)>=10 or number==round(number) else f'{number:.1f}'
 # A short unit stays if it fits the column; long or unprintable ones (µg/m³) are left to the label.
 return f'{value} {unit}' if unit.isascii() and unit and len(value)+1+len(unit)<=6 else value

def context_snapshot(design,config,states):
 def get(entity):
  state=states(entity) if entity else None
  available=state is not None and state.state not in ('unknown','unavailable')
  return state,available
 modules=[]
 for m in design['modules']:
  if m['type']=='lighting':
   assigned=[s for s in design['slots'] if s['id'] in m['slots'] and s['enabled']]
   values=[(room_state(config,s['id'],states),False) for s in assigned]
   values=[(state,state is not None and state.state in ('on','off')) for state,_ in values]
   on=sum(1 for state,ok in values if ok and state.state=='on')
   available=bool(values) and any(ok for _,ok in values)
   scenes=[states(binding(config,m,item['id'])) for item in descriptors(m)]
   scenes_ready=any(state is not None and state.state!='unavailable' for state in scenes)
   value=(f'{on} light'+('s' if on!=1 else '')+' on' if on else 'All off') if available else 'Scenes ready' if scenes_ready else 'Unavailable'
   badge,active=('On' if on else 'Off',bool(on)) if available else ('',False)
   available=available or scenes_ready
  else:
   items=descriptors(m)
   entity=binding(config,m,items[0]['id']) if items else config.get('module_bindings',{}).get(m['id'])
   state,available=get(entity)
   attrs=state.attributes if state else {};badge,active='',False
   if available and m['type']=='climate':
    current,target=degrees(attrs.get('current_temperature')),degrees(attrs.get('temperature'))
    action=attrs.get('hvac_action');active=action in ('heating','cooling','drying','fan','preheating','defrosting');badge='Off' if state.state=='off' else friendly(action) if active else 'Idle'
    # The summary carries the running state, so tiles need no separate pill: "70° · Heating to 72°".
    verb=friendly(action) if action in ('heating','cooling') else 'Set'
    value=f'{current} · Off' if state.state=='off' and current else f'{current} · {verb} to {target}' if current and target and (current!=target or verb!='Set') else current or target or friendly(state.state)
   elif available and m['type']=='music':
    playing=state.state=='playing';badge,active=friendly(state.state),playing
    value=' · '.join(v for v in ('' if playing else friendly(state.state),str(attrs.get('media_title') or ''),str(attrs.get('media_artist') or '')) if v) or friendly(state.state)
   elif available and m['type']=='weather':
    temperature=degrees(attrs.get('temperature'))
    value=' · '.join(v for v in (temperature,condition(state.state)) if v)
   elif available:
    data=module_state(m['type'],state,entity in config.get('_timer_finished',set()))
    value='Old data' if data['stale'] else 'Finished' if data.get('finished') else data['value']
    if m['type'] in ('switches','covers','timer'):
     active=state.state in ('on','open','opening','closing','active');badge='Finished' if data.get('finished') else data['value'].split(' · ')[0]
   else: value='Unavailable'
   # "Ready" says nothing on a tile of shortcuts; name what it holds instead.
   if m['type']=='actions' and items:value=items[0]['label'] if len(items)==1 else f'{len(items)} actions'
   if m['type'] in ('security','status') and len(items)>1:
    watched=[(item,states(binding(config,m,item['id']))) for item in items]
    flagged=[(item,s) for item,s in watched if needs_attention(s)]
    available=any(s is not None and s.state not in ('unknown','unavailable') for _,s in watched)
    value='Unavailable' if not available else f"{flagged[0][0]['label']} · {readable_state(flagged[0][1])}" if len(flagged)==1 else f'{len(flagged)} need attention' if flagged else 'All clear'
    active=bool(flagged);badge='Check' if flagged else ''
  extra={}
  if m['type']=='tides' and m['id'] in config.get('tide_locations',{}):
   tide=config.get('_environment',{}).get(m['id'],{});available=tide.get('available',False);value=tide.get('value','Loading tide predictions');extra={k:tide[k] for k in ('curve','stale','start_epoch','end_epoch') if k in tide}
  modules.append({'id':m['id'],'value':str(value)[:60],'available':available,'badge':str(badge)[:16],'active':bool(active),**extra})
 readings=[]
 now=datetime.now(timezone.utc)
 for r in design['readings']:
  state,available=get(config.get('reading_bindings',{}).get(r['id']))
  attrs=state.attributes if state else {}
  updated=getattr(state,'last_reported',None) or getattr(state,'last_updated',None)
  age=max(0,int((now-updated).total_seconds())) if isinstance(updated,datetime) and updated.tzinfo else None
  readings.append({'id':r['id'],'value':reading_value(state)[:24],'available':available,'stale':available and age is not None and age>900,'age_seconds':age})
 return {'v':1,'modules':modules,'readings':readings}
