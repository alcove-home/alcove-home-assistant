"""Capability-aware module controls and scoped service routing using public HA state."""
import math
import time
from .music_library import favorites
from .modules import DOMAINS, module_state, action_plan, string_choices
from .design import clock_24h
from datetime import datetime
from zoneinfo import ZoneInfo

# Public ClimateEntityFeature values: target, range, humidity, fan, preset.
TARGET, RANGE, HUMIDITY, FAN, PRESET = 1, 2, 4, 8, 16

def number(value):
    if type(value) not in (int,float): return None
    try: return value if math.isfinite(value) else None
    except OverflowError: return None

def choices(value):
    return [s for s in value if isinstance(s, str) and 0 < len(s.encode()) <= 40][:12] if isinstance(value, (list, tuple)) else []

def climate_state(state, celsius=False):
    a = state.attributes if state else {}
    available = state is not None and state.state not in ('unknown', 'unavailable')
    features = a.get('supported_features', 0)
    # HA exposes IntFlag values in-process; JSON clients see plain integers.
    features = int(features) if isinstance(features, int) and not isinstance(features, bool) else 0
    minimum, maximum = number(a.get('min_temp')), number(a.get('max_temp'))
    step = number(a.get('target_temp_step'))
    bounds = minimum is not None and maximum is not None and minimum < maximum
    mode = state.state if available else 'unavailable'
    range_mode = bool(features & RANGE) and (mode == 'heat_cool' or not features & TARGET)
    return {'available': available, 'mode': mode, 'action': str(a.get('hvac_action') or ('off' if mode == 'off' else 'idle'))[:32],
            'current': number(a.get('current_temperature')), 'target': number(a.get('temperature')),
            'low': number(a.get('target_temp_low')), 'high': number(a.get('target_temp_high')),
            'min': minimum, 'max': maximum, 'step': step if step and step > 0 else 0.5 if celsius else 1,
            'temperature_control': bool(features & (TARGET | RANGE)), 'range': range_mode, 'adjustable': bool(available and bounds and features & (RANGE if range_mode else TARGET) and mode != 'fan_only'),
            'modes': choices(a.get('hvac_modes')), 'fan_modes': choices(a.get('fan_modes')) if features & FAN else [],
            'presets': choices(a.get('preset_modes')) if features & PRESET else [],
            'fan': str(a.get('fan_mode', ''))[:40], 'preset': str(a.get('preset_mode', ''))[:40],
            'humidity': number(a.get('current_humidity')), 'target_humidity': number(a.get('humidity')),
            'humidity_control': bool(features & HUMIDITY), 'min_humidity': number(a.get('min_humidity')) if number(a.get('min_humidity')) is not None else 0,
            'max_humidity': number(a.get('max_humidity')) if number(a.get('max_humidity')) is not None else 100}

def descriptors(module):
    return module.get('scenes', []) if module['type'] == 'lighting' else module.get('devices', []) if module['type'] == 'climate' else module.get('items', [])

def binding(config, module, target):
    entity = config.get('control_bindings', {}).get(module['id'], {}).get(target)
    # Preserve the original single climate assignment when opening an older design.
    if not entity and target == 'primary' and not descriptors(module):
        entity = config.get('module_bindings', {}).get(module['id'])
    return entity

def control_snapshot(design, config, states):
    modules = []
    for m in design['modules']:
        if not m['enabled']:
            continue
        items = descriptors(m)
        if m['type'] != 'lighting' and not items:
            items = [{'id': 'primary', 'label': m['label'], 'room': design['room_name']}]
        targets = []
        for item in items:
            entity = binding(config, m, item['id'])
            state = states(entity) if entity else None
            data = climate_state(state,config.get('_celsius',False)) if m['type'] == 'climate' else {'available': state is not None and state.state != 'unavailable'} if m['type']=='lighting' else module_state(m['type'],state,entity in config.get('_timer_finished',set()))
            if m['type']=='weather':data.update(config.get('_environment',{}).get(entity,{}))
            if m['type']=='tides' and m['id'] in config.get('tide_locations',{}):data=config.get('_environment',{}).get(m['id'],{'available':False,'value':'Loading tide predictions','curve':[],'commands':[]})
            if state and state.attributes.get('device_class')=='timestamp' and data.get('available'):
                try:
                    stamp=datetime.fromisoformat(state.state)
                    if stamp.tzinfo:data['value']=stamp.astimezone(ZoneInfo(config.get('time_zone','UTC'))).strftime('%a %H:%M' if clock_24h(design,config.get('_country')) else '%a %-I:%M %p')
                except (ValueError,TypeError):pass
            if m['type']=='music':
                library=favorites(config,entity);raw_sources=state.attributes.get('source_list',[]) if state else [];offered=list(dict.fromkeys((raw_sources if isinstance(raw_sources,list) else [])+list(library)))
                data['sources']=string_choices(offered)
                if library and state and int(state.attributes.get('supported_features',0))&512:data['commands']=list(dict.fromkeys(data['commands']+['source']))
                chosen=config.get('music_sources',{}).get(m['id'],{}).get(item['id'])
                if chosen is not None:
                    data['sources']=string_choices([v for v in (offered if isinstance(offered,list) else []) if v in chosen])
                members=state.attributes.get('group_members',[]) if state else []
                members=members if isinstance(members,list) else []
                data['grouped']=len(members)>1
                assigned_members=[other['id'] for other in items if binding(config,m,other['id']) in members]
                data['group_representative']=not data['grouped'] or not assigned_members or item['id']==assigned_members[0]
                data['group_members']=[str((states(e).attributes.get('friendly_name') if states(e) else None) or e.split('.')[-1])[:40] for e in members if isinstance(e,str)][:12]
                data['group_label']=' + '.join(data['group_members'])[:120] if data['grouped'] else 'Individual speaker'
                data['speakers']=[{'id':other['id'],'label':other['label'],'joined':binding(config,m,other['id']) in members}
                    for other in items if other['id']!=item['id'] and binding(config,m,other['id'])!=entity
                    and binding(config,m,other['id']) and module_state('music',states(binding(config,m,other['id'])))['available'] and 'join' in module_state('music',states(binding(config,m,other['id'])))['commands']]
            targets.append({'id': item['id'], **data})
        modules.append({'id': m['id'], 'targets': targets})
    return modules

class ModuleCommands:
    def __init__(self, router):
        self.router = router
        self.pending = None
        self.result = None

    def snapshot(self):
        p = self.pending
        if p:
            state = self.router.states(p['entity'])
            actual = state.state if p['attribute'] == 'state' and state else state.attributes.get(p['attribute']) if state else None
            expected = p['value']
            matches = abs(actual-expected) < 0.01 if number(actual) is not None and number(expected) is not None else actual == expected
            if p.get('group_join'):matches=isinstance(actual,list) and expected in actual
            if p.get('group_leave'):matches=isinstance(actual,list) and len(actual)<=1
            if matches:
                self.result['status'] = 'confirmed'; self.pending = None
            elif time.monotonic()-p['started'] >= 15:
                self.result['status'] = 'not_confirmed'; self.pending = None
        return dict(self.result) if self.result else None

    async def command(self, data):
        self.snapshot()
        # One outstanding module command per display, including across device navigation.
        if self.pending and not (data.get('action') in ('stop','tilt_stop') and self.result and self.result.get('module')==data.get('module') and self.result.get('target')==data.get('target')):
            return False
        r = self.router
        design = r.config.get('design', {})
        module = next((m for m in design.get('modules', []) if m['id'] == data.get('module') and m['enabled']), None)
        if module is None or module['type'] not in ('lighting', 'climate', 'switches','covers','timer','music','actions'):
            return False
        target = data.get('target')
        ids = [d['id'] for d in descriptors(module)] or (['primary'] if module['type'] != 'lighting' else [])
        if target not in ids:
            return False
        entity = binding(r.config, module, target)
        state = r.states(entity) if entity else None
        if state is None or state.state == 'unavailable' or (module['type']=='climate' and state.state=='unknown'):
            return False
        action, value = data.get('action'), data.get('value')
        args = {'entity_id': entity}; attribute = None
        if module['type'] == 'lighting':
            if action != 'scene' or not entity.startswith('scene.'):
                return False
            domain, service = 'scene', 'turn_on'
        elif module['type']=='climate':
            if not entity.startswith('climate.'):
                return False
            c = climate_state(state,r.config.get('_celsius',False)); domain = 'climate'
            if action in ('temperature', 'low', 'high'):
                if not c['adjustable'] or number(value) is None or not c['min'] <= value <= c['max']:
                    return False
                if abs((value-c['min'])/c['step']-round((value-c['min'])/c['step'])) > 0.001:
                    return False
                if c['range']:
                    if action not in ('low', 'high') or c['low'] is None or c['high'] is None:
                        return False
                    low, high = (value, c['high']) if action == 'low' else (c['low'], value)
                    if low >= high: return False
                    args.update(target_temp_low=low, target_temp_high=high)
                    attribute = 'target_temp_low' if action == 'low' else 'target_temp_high'
                else:
                    if action != 'temperature': return False
                    args['temperature'] = value; attribute = 'temperature'
                service = 'set_temperature'
            elif action in ('mode', 'fan', 'preset'):
                key, attribute, service = {'mode':('modes', 'state', 'set_hvac_mode'), 'fan':('fan_modes', 'fan_mode', 'set_fan_mode'), 'preset':('presets', 'preset_mode', 'set_preset_mode')}[action]
                if not isinstance(value, str) or value not in c[key]: return False
                args[{'mode':'hvac_mode','fan':'fan_mode','preset':'preset_mode'}[action]] = value
            elif action == 'humidity':
                if not c['humidity_control'] or type(value) is not int or not c['min_humidity'] <= value <= c['max_humidity']: return False
                service, attribute = 'set_humidity', 'humidity'; args['humidity'] = value
            else:
                return False
        elif module['type']=='music' and action in ('join','unjoin'):
            if action not in module_state('music',state)['commands']:return False
            domain,service='media_player',action
            attribute='group_members'
            if action=='join':
                if not isinstance(value,str) or value not in ids or value==target:return False
                member=binding(r.config,module,value)
                if not member or member==entity or not module_state('music',r.states(member))['available'] or 'join' not in module_state('music',r.states(member))['commands']:return False
                args['group_members']=[member];value=member
            else:value=[]
        else:
            if module['type']=='music' and action=='source':
                chosen=r.config.get('music_sources',{}).get(module['id'],{}).get(data['target'])
                if chosen is not None and value not in chosen:return False
            if module['type']=='timer'  and action=='dismiss' and entity in r.config.get('_timer_finished',set()):
                plan=('timer','dismiss',{'entity_id':entity},None,None)
            elif module['type']=='music' and action=='source' and value in favorites(r.config,entity) and int(state.attributes.get('supported_features',0))&512:
                plan=('media_player','play_media',{'entity_id':entity,**favorites(r.config,entity)[value]},None,None)
            else:plan=action_plan(module['type'],state,entity,action,value)
            if plan is None:return False
            domain,service,args,attribute,value=plan
            if module['type']=='timer':r.config.get('_timer_finished',set()).discard(entity)
        r.seen[data['session']] = data['seq']
        self.result = {k:data[k] for k in ('session','seq','module','target')}; self.result['status'] = 'pending'
        self.pending=None
        if attribute:
            self.pending = {'entity':entity,'attribute':attribute,'value':value,'started':time.monotonic()}
        if self.pending and module['type']=='music' and action in ('join','unjoin'):
            self.pending['group_join']=action=='join';self.pending['group_leave']=action=='unjoin'
        try:
            if service!='dismiss':await r.call(domain, service, args)
        except Exception:
            self.pending = None; self.result['status'] = 'failed'
            return False
        if not attribute: self.result['status'] = 'scene_sent' if module['type']=='lighting' else 'command_sent'
        self.snapshot()
        return True
