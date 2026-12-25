"""Transport-independent v1 lighting routing. No entity IDs accepted from devices."""
import json
import math
import re
import time
from uuid import uuid4
from .controls import ModuleCommands
from .rooms import room_state, can_dim, light_color

DOMAIN = 'touchscreen_controller'
VERSION = 1
SLOTS = ('bed', 'hall')  # Legacy setup form only.

def light_slots(config):
    design = config.get('design')
    return tuple(s['id'] for s in design['slots']) if design else SLOTS

def validate_config(config, states):
    errors = {}
    if not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,47}', config.get('display_id', '')):
        errors['display_id'] = 'invalid_display_id'
    for slot in light_slots(config):
        entity = config.get(slot, '')
        if not isinstance(entity, str) or not re.fullmatch(r'light\.[a-z0-9_]+', entity) or states(entity) is None:
            errors[slot] = 'invalid_light'
    return errors

class Router:
    def __init__(self, config, states, call):
        self.config = dict(config)
        self.states = states
        self.call = call
        self.token = uuid4().hex
        self.seen = {}
        self.modules = ModuleCommands(self)
        self.light_pending = {}
        self.light_result = {}
        self.room_last_state = {}

    def snapshot(self, slot):
        state = room_state(self.config, slot, self.states)
        if slot in self.config.get('room_bindings', {}):
            if state and state.state in ('on','off'):
                self.room_last_state[slot] = state
            else:
                # Quiet room controls retain their last known state; no offline
                # member count or availability warning goes to the display.
                state = self.room_last_state.get(slot)
                if state is None:
                    from types import SimpleNamespace
                    state = SimpleNamespace(state='off',attributes={})
        available = state is not None and state.state in ('on', 'off')
        attrs = state.attributes if state else {}
        modes = set(attrs.get('supported_color_modes') or [])
        dimmable = bool(modes - {'onoff', 'unknown'})
        value = attrs.get('brightness')
        brightness = round(value / 2.55) if isinstance(value, (int, float)) and math.isfinite(value) else 0
        pending = self.light_pending.get(slot)
        if pending:
            expected = pending['expected']
            members = [self.states(e) for e in pending['entities']]
            matched = bool(members) and all(s and (s.state==expected if isinstance(expected,str) else s.state=='on' and type(s.attributes.get('brightness')) in (int,float) and abs(s.attributes['brightness']/2.55-expected)<=1) for s in members)
            if matched or time.monotonic()-pending['started']>=15:
                self.light_result[slot] = 'confirmed' if matched else 'not_confirmed'
                self.light_pending.pop(slot,None)
        frame = {'status': 'pending' if slot in self.light_pending else self.light_result.get(slot,''), 'v': VERSION, 'token': self.token, 'state': state.state if available else 'unavailable',
                'brightness': max(0, min(100, brightness)), 'dimmable': dimmable,
                'label': self.config.get(f'{slot}_label') or attrs.get('friendly_name', slot.title())}
        # The slider shows the light's own colour while it is on.
        color = light_color(state) if state is not None and frame['state'] == 'on' else None
        if color:
            frame['color'] = int(color[0]) << 16 | int(color[1]) << 8 | int(color[2])
        return frame

    async def command(self, payload, retained=False):
        if retained or len(payload) > 1024:
            return False
        try:
            data = json.loads(payload)
        except (ValueError, TypeError):
            return False
        if not isinstance(data, dict) or type(data.get('v')) is not int or data.get('v') not in (1, 2) or data.get('token') != self.token:
            return False
        slot, action, seq = data.get('slot'), data.get('action'), data.get('seq')
        if type(seq) is not int or seq < 0:
            return False
        # A bounded replay window; firmware starts a fresh random session each boot.
        session = data.get('session')
        if not isinstance(session, str) or not re.fullmatch(r'[a-zA-Z0-9_-]{1,48}', session):
            return False
        if seq <= self.seen.get(session, -1) or (session not in self.seen and len(self.seen) >= 128):
            return False
        if data['v'] == 2:
            return await self.modules.command(data)
        if slot not in light_slots(self.config) or action not in ('toggle', 'brightness'):
            return False
        if 'design' in self.config and not any(s['id'] == slot and s['enabled'] for s in self.config['design']['slots']):
            return False
        if self.config.get('design', {}).get('schema') == 2 and not any(m['type']=='lighting' and m['enabled'] and slot in m['slots'] for m in self.config['design']['modules']):
            return False
        snapshot = self.snapshot(slot)
        if snapshot['state'] == 'unavailable' or (slot in self.light_pending and action != 'brightness'):
            return False
        room = self.config.get('room_bindings', {}).get(slot)
        entities = [e for e in room['entities'] if (s := self.states(e)) and s.state in ('on','off')] if room else [self.config[slot]]
        if not entities:return False
        service, args = ('turn_off' if snapshot['state']=='on' else 'turn_on') if room else 'toggle', {'entity_id': entities if room else self.config[slot]}
        expected = 'off' if snapshot['state']=='on' else 'on'
        if action == 'brightness':
            value = data.get('value')
            if type(value) is not int or not 0 <= value <= 100 or not snapshot['dimmable']:
                return False
            service = 'turn_on' if value else 'turn_off'
            expected = value if value else 'off'
            if value:
                args['brightness_pct'] = value
                # On/off lights in a room stay as they are; only lights that dim are sent a level.
                if room:
                    entities = [e for e in entities if can_dim(self.states(e))]
                    args['entity_id'] = entities
        self.seen[session] = seq
        self.light_pending[slot] = {'expected':expected,'started':time.monotonic(),'entities':list(entities)}
        try:
            await self.call('light', service, args)
        except Exception:
            self.light_pending.pop(slot,None); self.light_result[slot]='failed'
            return False
        self.snapshot(slot)
        return True
