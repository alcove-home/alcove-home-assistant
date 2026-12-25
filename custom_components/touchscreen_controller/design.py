"""Versioned module design. HA owns all entity bindings separately."""
from copy import deepcopy
import json
from pathlib import Path
import re
from .modules import CATALOG, ICONS
SPEC = json.loads((Path(__file__).parent/'design-spec.json').read_text())
KINDS = {'lighting':None,'climate':'climate','music':'media_player','weather':'weather'} | {kind:values[2][0] for kind,values in CATALOG.items()}
BEHAVIOR = {'dim_after_s':60,'dim_brightness':25,'night_enabled':False,'night_start':1320,'night_end':420,'night_brightness':5,'home_after_s':120,'clock_format':'auto','evening_enabled':False,'evening_brightness':30}
CLOCK_FORMATS=('auto','12','24')
TEXT_SIZES=('standard','large')
# Home Assistant keeps 12/24-hour per user, so Automatic goes by the home's country.
TWELVE_HOUR_COUNTRIES={'US','CA','AU','NZ','IN','PH','PK','BD','EG','SA','CO','MY'}
MODEL_ORIENTATIONS={'bedroom_p4':'portrait','kitchen_s3':'square'}
DEFAULT = {'schema':2,'model':'bedroom_p4','orientation':'portrait','room_name':'My Room',
 'palette':'coastal','mode':'light','layout':'tiles','behavior':deepcopy(BEHAVIOR),'rotation':0,'text_size':'standard',
 'branding':{'kind':'neutral','initials':'','size':'medium'},
 'readings':[{'id':key,'label':label,'enabled':True} for key,label in [('outside','Out'),('room','Room'),('humidity','Hum'),('air','Air')]],
 'modules':[{'id':kind,'type':kind,'label':label,'enabled':True,'summary':True,'slots':['bed','hall'] if kind=='lighting' else []} for kind,label in [('lighting','Lighting'),('climate','Climate'),('music','Music'),('weather','Weather')]],
 'slots':[{'id':'bed','enabled':True,'label':''},{'id':'hall','enabled':True,'label':''}]}

ROTATIONS=(0,90,180,270)
ROTATION_MIN_VERSION={0:(0,),180:(0,9,7),90:(0,9,8),270:(0,9,8)}

INTERFACE_MIN_VERSION=(0,9,11)
EVENING_MIN_VERSION=(0,9,18)

def evening_supported(version):
 """Older firmware rejects the evening limit. An unknown version is left to the display to judge."""
 if not isinstance(version,str) or not re.fullmatch(r'\d+(?:\.\d+)+',version):return True
 return tuple(int(part) for part in version.split('.'))>=EVENING_MIN_VERSION

def interface_options_supported(version):
 """Older firmware rejects Large text and a changed return-to-Home time. An unknown version is left to the display to judge."""
 if not isinstance(version,str) or not re.fullmatch(r'\d+(?:\.\d+)+',version):return True
 return tuple(int(part) for part in version.split('.'))>=INTERFACE_MIN_VERSION

def uses_interface_options(design):
 return design.get('text_size','standard')!='standard' or design.get('behavior',{}).get('home_after_s',BEHAVIOR['home_after_s'])!=BEHAVIOR['home_after_s']

def clock_24h(design,country=None):
 choice=(design or {}).get('behavior',{}).get('clock_format','auto')
 if choice in ('12','24'):return choice=='24'
 return bool(country) and country not in TWELVE_HOUR_COUNTRIES

def rotation_supported(version,rotation):
 """Older firmware rejects a design it cannot rotate. An unknown version is left to the display to judge."""
 if not isinstance(version,str) or not re.fullmatch(r'\d+(?:\.\d+)+',version):return True
 return tuple(int(part) for part in version.split('.'))>=ROTATION_MIN_VERSION[rotation]

def rotation_options(model,version):
 """The rotations this display can use. A sideways portrait would need a landscape layout."""
 # While a display is offline its firmware is unknown, so offer only what every recent build reads.
 return [r for r in ROTATIONS if (model=='kitchen_s3' or not r%180) and rotation_supported(version,r) and (isinstance(version,str) or not r%180)]

def design_payload(design):
 """The design as sent to a display. Firmware rejects unknown keys, so each rotation uses the oldest form that expresses it."""
 value={key:item for key,item in design.items() if key not in ('rotation','text_size')};rotation=design.get('rotation',0)
 if design.get('text_size','standard')!='standard':value['text_size']=design['text_size']
 if isinstance(value.get('behavior'),dict):
  # The clock text is written by Home Assistant. Firmware assumes the default return-to-Home time.
  behavior={key:item for key,item in value['behavior'].items() if key!='clock_format'}
  if behavior.get('home_after_s')==BEHAVIOR['home_after_s']:behavior.pop('home_after_s')
  # Firmware before 0.9.18 rejects the evening keys, so they are sent only when the limit is on.
  if not behavior.get('evening_enabled'):behavior.pop('evening_enabled',None);behavior.pop('evening_brightness',None)
  value['behavior']=behavior
 if rotation==180:value['flip_display']=True
 elif rotation:value['rotation']=rotation
 return value

def valid_text(value,limit,blank=False):
 return isinstance(value,str) and (blank or bool(value.strip())) and len(value.encode())<=limit and not any(ord(c)<32 for c in value)


def validate_design(value):
 if isinstance(value,dict) and 'behavior' not in value:value={**value,'behavior':deepcopy(BEHAVIOR)}
 if isinstance(value,dict) and isinstance(value['behavior'],dict) and set(value['behavior'])<set(BEHAVIOR):value={**value,'behavior':{**BEHAVIOR,**value['behavior']}}
 if isinstance(value,dict) and 'text_size' not in value:value={**value,'text_size':'standard'}
 if isinstance(value,dict) and 'rotation' not in value:
  value={key:item for key,item in value.items() if key!='flip_display'}|{'rotation':180 if value.get('flip_display') is True else 0}
 if not isinstance(value,dict) or set(value)!=set(DEFAULT) or type(value.get('schema')) is not int or value['schema']!=2:
  raise ValueError('Design fields do not match schema 2')
 if type(value['rotation']) is not int or value['rotation'] not in ROTATIONS:raise ValueError('Invalid display rotation')
 if value['rotation']%180 and value.get('model')!='kitchen_s3':raise ValueError('Only square displays can rotate 90 degrees')
 b=value['behavior']
 if not isinstance(b,dict) or set(b)!=set(BEHAVIOR) or type(b['night_enabled']) is not bool or type(b['evening_enabled']) is not bool:raise ValueError('Invalid dimming settings')
 for key,low,high in [('dim_after_s',0,3600),('dim_brightness',1,100),('night_start',0,1439),('night_end',0,1439),('night_brightness',0,100),('home_after_s',0,3600),('evening_brightness',1,100)]:
  if type(b[key]) is not int or not low<=b[key]<=high:raise ValueError('Invalid '+key)
 if b['clock_format'] not in CLOCK_FORMATS:raise ValueError('Invalid clock format')
 if value['text_size'] not in TEXT_SIZES:raise ValueError('Invalid text size')
 if b['night_start']==b['night_end']:raise ValueError('Night start and end must differ')
 for key,allowed in [('model',MODEL_ORIENTATIONS),('orientation',MODEL_ORIENTATIONS.values()),('palette',SPEC['palettes']),('mode',SPEC['modes']),('layout',SPEC['layouts'])]:
  if not isinstance(value[key],str) or value[key] not in allowed: raise ValueError('Unsupported '+key)
 if MODEL_ORIENTATIONS[value['model']]!=value['orientation']:raise ValueError('Model and orientation do not match')
 if not valid_text(value['room_name'],48): raise ValueError('Room name must contain 1–48 UTF-8 bytes')
 slots=value['slots']
 if not isinstance(slots,list) or len(slots)>24: raise ValueError('At most 24 lighting controls are supported')
 for slot in slots:
  if not isinstance(slot,dict) or set(slot)!={'id','enabled','label'} or not isinstance(slot['id'],str) or not re.fullmatch('(?:bed|hall|room_[a-z0-9]{1,19})',slot['id']) or type(slot['enabled']) is not bool or not valid_text(slot['label'],48,True): raise ValueError('Invalid lighting slot')
 if len({s['id'] for s in slots})!=len(slots): raise ValueError('Duplicate lighting slot')
 modules=value['modules']
 if not isinstance(modules,list) or len(modules)>12: raise ValueError('At most twelve modules are supported')
 ids=[]
 for module in modules:
  if not isinstance(module,dict) or not {'id','type','label','enabled','summary','slots'} <= set(module) or set(module)-{'id','type','label','enabled','summary','slots','scenes','devices','items'}: raise ValueError('Invalid module fields')
  if not isinstance(module['id'],str) or not re.fullmatch('[a-z][a-z0-9_-]{0,31}',module['id']) or module['id'] in ('home','settings') or module['type'] not in KINDS or not valid_text(module['label'],48) or type(module['enabled']) is not bool or type(module['summary']) is not bool: raise ValueError('Invalid module')
  members=module['slots']
  if not isinstance(members,list) or any(not isinstance(s,str) or s not in {slot['id'] for slot in slots} for s in members) or len(members)!=len(set(members)) or (module['type']!='lighting' and members): raise ValueError('Invalid module lighting membership')
  for key,kind,limit in [('scenes','lighting',24),('devices','climate',4),('items',module['type'],4)]:
   items=module.get(key,[])
   if not isinstance(items,list) or len(items)>limit or (module['type']!=kind and items): raise ValueError('Invalid '+key)
   seen_items=set()
   for item in items:
    fields={'id','label','room'} if key=='devices' else {'id','label','icon'} if key=='items' else {'id','label'}
    if key=='scenes' and isinstance(item,dict) and 'room' in item:
     fields.add('room')
     if item['room'] not in members:raise ValueError('Scene room must belong to the lighting module')
    if not isinstance(item,dict) or set(item)!=fields or not isinstance(item['id'],str) or not re.fullmatch('[a-z][a-z0-9_-]{0,23}',item['id']) or item['id'] in seen_items or not valid_text(item['label'],32) or (key=='devices' and not valid_text(item['room'],32)): raise ValueError('Invalid '+key+' item')
    if key=='items' and (module['type'] in ('lighting','climate') or item['icon'] not in ICONS): raise ValueError('Invalid module item')
    seen_items.add(item['id'])
  ids.append(module['id'])
 if len(ids)!=len(set(ids)): raise ValueError('Duplicate module identity')
 if value['layout']=='tiles' and sum(m['enabled'] for m in modules)>4:raise ValueError('Tiles supports at most four visible modules. Choose Rows for more modules.')
 readings=value['readings']
 if not isinstance(readings,list) or len(readings)>4: raise ValueError('At most four readings are supported')
 seen=set()
 for reading in readings:
  if not isinstance(reading,dict) or set(reading)!={'id','label','enabled'} or reading['id'] not in ('outside','room','humidity','air') or reading['id'] in seen or not valid_text(reading['label'],16) or type(reading['enabled']) is not bool: raise ValueError('Invalid reading')
  seen.add(reading['id'])
 b=value['branding']
 if not isinstance(b,dict) or set(b) not in ({'kind','initials','size'}, {'kind','initials','size','pixels','night_pixels'}) or b['kind'] not in ('neutral','initials','none','image') or b['size'] not in ('small','medium','large') or not valid_text(b['initials'],12,True) or len(b['initials'])>3: raise ValueError('Invalid home icon')
 if b['kind']=='image' and (not isinstance(b.get('pixels'),str) or not re.fullmatch('[0-9a-f]{24576}',b['pixels'])): raise ValueError('Upload a home icon')
 for key in ('pixels','night_pixels'):
  if key in b and (not isinstance(b[key],str) or (b[key] and not re.fullmatch('[0-9a-f]{24576}',b[key]))): raise ValueError('Invalid home icon image')
 if b['kind']=='initials' and not b['initials'].strip(): raise ValueError('Enter one to three initials')
 return deepcopy(value)

def migrate_design(value):
 if not isinstance(value,dict): raise ValueError('Invalid saved design')
 if value.get('schema')==2:
  migrated=deepcopy(value)
  if tiles_over_capacity(migrated):migrated['layout']='large_buttons'
  return validate_design(migrated)
 if type(value.get('schema')) is not int or value['schema']!=1: raise ValueError('Unsupported design schema')
 migrated=deepcopy(DEFAULT)
 for key in ('room_name','model','orientation','palette','mode','layout','slots'):
  if key in value: migrated[key]=deepcopy(value[key])
 migrated['modules'][0]['enabled']=any(s['enabled'] for s in migrated['slots'])
 migrated['modules'][0]['slots']=[s['id'] for s in migrated['slots']]
 return validate_design(migrated)

def tiles_over_capacity(value):
 return isinstance(value,dict) and value.get('layout')=='tiles' and isinstance(value.get('modules'),list) and sum(isinstance(m,dict) and m.get('enabled') is True for m in value['modules'])>4

def design_from_config(config):
 model=config.get('hardware_model','bedroom_p4')
 if model not in MODEL_ORIENTATIONS:raise ValueError('Unsupported display hardware')
 if 'design' in config:
  value=migrate_design(config['design'])
  if value['model']!=model:raise ValueError('Saved design belongs to another hardware profile')
  for module in value['modules']:
   if module['type']=='lighting':
    for scene in module.get('scenes',[]):
     entity=config.get('control_bindings',{}).get(module['id'],{}).get(scene['id']);room=config.get('_scene_rooms',{}).get(entity)
     if 'room' not in scene and module['slots']:scene['room']=room if room in module['slots'] else module['slots'][0]
  return value
 value=deepcopy(DEFAULT)
 value.update(model=model,orientation=MODEL_ORIENTATIONS[model])
 for slot in value['slots']: slot['label']=config.get(slot['id']+'_label','')
 return validate_design(value)

def geometry(design,page=0):
 active=[m for m in design['modules'] if m['enabled']]
 if design['model']=='kitchen_s3':
  readings=any(r['enabled'] for r in design['readings'])
  rows=design['layout']=='large_buttons';top=248 if readings else 172
  count=len(active);result={};tile_height=(460-top-14)//2 if count>=3 else 460-top
  for i,m in enumerate(active):
   span=rows or count==1 or count==3 and i==2
   result[m['id']]=[20 if span else 20+i%2*227,top+(i*102 if rows else i//2*(tile_height+14)),440 if span else 213,88 if rows else tile_height]
  return result
 if design['layout']=='large_buttons':
  top=310 if any(r['enabled'] for r in design['readings']) else 220
  return {m['id']:[20,top+i*94,440,88] for i,m in enumerate(active)}
 capacity=4
 shown=active[page*capacity:(page+1)*capacity]
 boxes=deepcopy(SPEC['layouts'][design['layout']][str(len(shown))])
 if not any(r['enabled'] for r in design['readings']):
  for box in boxes: box[1]-=90
 return dict(zip([m['id'] for m in shown],boxes))
