"""Module catalog, bounded public state and capability-gated action plans."""
from datetime import datetime,timezone
import math

CATALOG = {
 'switches': ('Switch','toggle-left',['switch','input_boolean','fan'],False),
 'covers': ('Shades & blinds','blinds',['cover'],False),
 'timer': ('Kitchen timer','timer',['timer'],False),
 'security': ('Security','shield-check',['alarm_control_panel','binary_sensor','sensor'],True),
 'tides': ('Tides','waves',['sensor'],True),
 'status': ('Home status','circle-check',['binary_sensor','sensor'],True),
 'traffic': ('Commute','route',['sensor'],True),
 'energy': ('Energy','zap',['sensor'],True),
 'garden': ('Garden','sprout',['sensor'],True),
 'actions': ('Actions','sparkles',['script','scene','button','input_button','input_boolean','switch'],False),
}
DOMAINS={kind:values[2] for kind,values in CATALOG.items()} | {'music':['media_player'],'weather':['weather'],'climate':['climate']}
ICONS=('fan','toggle-left','lightbulb','thermometer','music-2','cloud-sun','blinds','timer','shield-check','waves','circle-check','route','zap','sprout','sparkles','panels-top-left')

def finite(value):
 if type(value) not in (int,float): return None
 try: return value if math.isfinite(value) else None
 except OverflowError:return None

def age_seconds(state):
 stamp=getattr(state,'last_reported',None) or getattr(state,'last_updated',None)
 return max(0,int((datetime.now(timezone.utc)-stamp).total_seconds())) if isinstance(stamp,datetime) and stamp.tzinfo else None

def duration_seconds(value):
 if not isinstance(value,str):return 0
 try:
  values=[float(v) for v in value.split(':')]
  result=sum(v*60**i for i,v in enumerate(reversed(values)))
  return max(0,min(86400,int(result))) if math.isfinite(result) else 0
 except (ValueError,OverflowError):return 0

def string_choices(value):
 return [v for v in value if isinstance(v,str) and 0<len(v.encode())<=64][:12] if isinstance(value,(list,tuple)) else []

# Product wording for raw HA states; anything unlisted is de-snaked and capitalised.
WORDS={'idle':'Idle','on':'On','off':'Off','open':'Open','closed':'Closed','opening':'Opening','closing':'Closing','playing':'Playing','paused':'Paused','buffering':'Loading','standby':'Standby',
 'heat':'Heat','cool':'Cool','heat_cool':'Auto','auto':'Auto','dry':'Dry','fan_only':'Fan','heating':'Heating','cooling':'Cooling','drying':'Drying','fan':'Fan','preheating':'Preheating','defrosting':'Defrosting'}
TIMER_WORDS={'idle':'Ready','active':'Running','paused':'Paused'}

def friendly(raw,words=WORDS):
 raw=str(raw or '')
 return words.get(raw) or WORDS.get(raw) or raw.replace('_',' ').capitalize()

def readable_state(state):
 if state is None or state.state in ('unknown','unavailable'):return '—'
 raw=str(state.state);a=state.attributes;kind=a.get('device_class')
 if str(getattr(state,'entity_id','')).startswith('binary_sensor.') and raw in ('on','off'):
  pair=('Open','Closed') if kind in ('door','window','opening','garage_door') else ('Detected','Clear') if kind in ('motion','occupancy','presence','smoke','gas','moisture','safety','tamper') else ('Low','Normal') if kind=='battery' else ('Connected','Disconnected') if kind=='connectivity' else ('Problem','OK') if kind=='problem' else ('On','Off')
  return pair[raw=='off']
 unit=a.get('unit_of_measurement')
 return (raw+' '+str(unit)).strip() if unit else raw.replace('_',' ').capitalize()

ALERT_CLASSES=('door','window','opening','garage_door','motion','occupancy','presence','smoke','gas','moisture','safety','tamper','battery','problem')
QUIET_CLASSES=('motion','occupancy','presence')

def needs_attention(state):
 """Something a person would want to know about; motion alone is ordinary."""
 if state is None or state.state in ('unknown','unavailable'):return False
 domain=str(getattr(state,'entity_id','')).split('.',1)[0];kind=state.attributes.get('device_class')
 if domain=='alarm_control_panel':return state.state in ('triggered','pending')
 return domain=='binary_sensor' and state.state=='on' and kind in ALERT_CLASSES and kind not in QUIET_CLASSES

def module_state(kind,state,finished=False):
 a=state.attributes if state else {};raw=state.state if state else 'unavailable';features=a.get('supported_features',0);features=int(features) if isinstance(features,int) and not isinstance(features,bool) else 0
 available=state is not None and raw not in ('unknown','unavailable')
 age=age_seconds(state);stale=available and age is not None and age>900 and str(getattr(state,'entity_id','')).split('.',1)[0] in ('sensor','weather')
 d={'available':available,'state':raw,'value':friendly(raw)[:80],'stale':stale,'age_seconds':age,'commands':[]}
 if kind=='switches':d.update(on=raw=='on',value='On' if raw=='on' else 'Off',commands=['toggle'] if raw in ('on','off') else [])
 elif kind=='covers':
  position=finite(a.get('current_position'))
  d.update(value=friendly(raw)+(f' · {round(position)}%' if position is not None and raw!='closed' else ''),position=position,tilt=finite(a.get('current_tilt_position')),commands=[name for bit,name in [(1,'open'),(2,'close'),(4,'position'),(8,'stop'),(16,'tilt_open'),(32,'tilt_close'),(64,'tilt_stop'),(128,'tilt')] if features&bit])
 elif kind=='music':
  d.update(title=str(a.get('media_title') or '')[:80],artist=str(a.get('media_artist') or '')[:60],volume=finite(a.get('volume_level')),muted=bool(a.get('is_volume_muted')),source=str(a.get('source') or '')[:64],sources=string_choices(a.get('source_list')),commands=[name for bit,name in [(1,'pause'),(4,'volume'),(8,'mute'),(16,'previous'),(32,'next'),(2048,'source'),(16384,'play'),(524288,'join'),(524288,'unjoin')] if features&bit])
 elif kind=='timer':
  remaining=duration_seconds(a.get('remaining',a.get('duration')))
  if raw=='active':
   try:remaining=max(0,min(86400,int((datetime.fromisoformat(a.get('finishes_at','')).astimezone(timezone.utc)-datetime.now(timezone.utc)).total_seconds())))
   except (ValueError,TypeError,OverflowError):remaining=None
  d.update(value=friendly(raw,TIMER_WORDS),remaining=remaining,duration=duration_seconds(a.get('duration')),finished=finished,commands=['start']+(['pause','cancel'] if raw=='active' else ['resume','cancel'] if raw=='paused' else [])+(['dismiss'] if finished else []))
 elif kind=='weather':
  from .environment import condition,weather_icon
  d['condition']=condition(raw);d['icon']=weather_icon(raw)
  d.update(temperature=finite(a.get('temperature')),unit=str(a.get('temperature_unit') or '')[:8],humidity=finite(a.get('humidity')),wind=finite(a.get('wind_speed')),wind_unit=str(a.get('wind_speed_unit') or '')[:12],pressure=finite(a.get('pressure')),pressure_unit=str(a.get('pressure_unit') or '')[:12])
 elif kind=='actions':
  domain=state.entity_id.split('.',1)[0] if state else ''
  toggle=domain in ('switch','input_boolean')
  d.update(available=state is not None and (raw in ('on','off') if toggle else raw!='unavailable'),commands=['toggle'] if toggle and raw in ('on','off') else [] if toggle else ['run'],value=('On' if raw=='on' else 'Off') if toggle else 'Ready',action_label=('Turn off' if raw=='on' else 'Turn on') if toggle else 'Activate scene' if domain=='scene' else 'Press button' if domain in ('button','input_button') else 'Run shortcut')
 else:d['value']=readable_state(state)[:80]
 if needs_attention(state):d['attention']=True
 if not d['available']:d['value']='Unavailable'
 return d

def action_plan(kind,state,entity,action,value):
 """Return service plan + expected state, or None. Never accepts a service/entity from the device."""
 if entity.split('.',1)[0] not in DOMAINS.get(kind,[]):return None
 d=module_state(kind,state);a=state.attributes
 if not d['available'] or action not in d['commands']:return None
 domain=entity.split('.',1)[0];args={'entity_id':entity};attribute=None;expected=None
 if kind=='switches':service='turn_off' if state.state=='on' else 'turn_on';attribute='state';expected='off' if state.state=='on' else 'on'
 elif kind=='covers':
  if action in ('position','tilt'):
   if type(value) is not int or not 0<=value<=100:return None
   service='set_cover_position' if action=='position' else 'set_cover_tilt_position';args['position' if action=='position' else 'tilt_position']=value;attribute='current_position' if action=='position' else 'current_tilt_position';expected=value
  else:
   service={'open':'open_cover','close':'close_cover','stop':'stop_cover','tilt_open':'open_cover_tilt','tilt_close':'close_cover_tilt','tilt_stop':'stop_cover_tilt'}[action]
   if action in ('open','close'):attribute='state';expected='open' if action=='open' else 'closed'
 elif kind=='music':
  if action in ('join','unjoin'):return None  # Grouping is scoped by ModuleCommands.
  domain='media_player';service={'play':'media_play','pause':'media_pause','previous':'media_previous_track','next':'media_next_track','volume':'volume_set','mute':'volume_mute','source':'select_source'}[action]
  if action=='volume':
   if finite(value) is None or not 0<=value<=1:return None
   args['volume_level']=value;attribute='volume_level';expected=value
  elif action=='mute':
   if type(value) is not bool:return None
   args['is_volume_muted']=value;attribute='is_volume_muted';expected=value
  elif action=='source':
   if not isinstance(value,str) or not 0<len(value.encode())<=64 or not isinstance(a.get('source_list'),list) or value not in a['source_list']:return None
   args['source']=value;attribute='source';expected=value
  elif action in ('play','pause'):attribute='state';expected='playing' if action=='play' else 'paused'
 elif kind=='timer':
  service='start' if action=='resume' else action
  if action=='start':
   if type(value) is not int or not 1<=value<=86400:return None
   args['duration']=value
  if action in ('start','resume','pause','cancel'):attribute='state';expected={'start':'active','resume':'active','pause':'paused','cancel':'idle'}[action]
 elif kind=='actions':
  if domain in ('switch','input_boolean'):service='turn_off' if state.state=='on' else 'turn_on';attribute='state';expected='off' if state.state=='on' else 'on'
  else:service='press' if domain in ('button','input_button') else 'turn_on'
 else:return None
 return domain,service,args,attribute,expected
