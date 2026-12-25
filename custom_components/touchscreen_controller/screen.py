"""Screen, Brightness and Display mode on the display, for Home Assistant automations.

The firmware offers them as ordinary ESPHome entities on the paired connection. Older
firmware has none of them; their Home Assistant entities then stay unavailable.
"""
from aioesphomeapi import BinarySensorInfo, NumberInfo, SelectInfo, SwitchInfo

CONTROLS = {'screen': (SwitchInfo, 'Screen'), 'brightness': (NumberInfo, 'Brightness'), 'mode': (SelectInfo, 'Display mode'),
            # Read only, Waveshare firmware only: see touch_report.py.
            'touch': (BinarySensorInfo, 'Touch problem')}


class ScreenControls:
    def __init__(self):
        self.client = None
        self.info = {}
        self.states = {}
        self.listeners = set()

    def bind(self, client, entities):
        self.client = client
        self.info = {}
        self.states = {}
        for name, (kind, label) in CONTROLS.items():
            found = [e for e in entities if isinstance(e, kind) and e.name == label]
            if len(found) == 1:
                self.info[name] = found[0]
        self.notify()
        return bool(self.info)

    def receive(self, state):
        for name, info in self.info.items():
            if state.key == info.key and not getattr(state, 'missing_state', False):
                if self.states.get(name) != state.state:
                    self.states[name] = state.state
                    self.notify()

    def disconnected(self):
        self.client = None
        self.states = {}
        self.notify()

    def available(self, name):
        return self.client is not None and name in self.info and name in self.states

    def options(self):
        info = self.info.get('mode')
        return list(info.options) if info else ['Light', 'Dark', 'Night']

    def command(self, name, value):
        if name == 'touch':
            raise ValueError('Touch problem is read only')
        if not self.available(name):
            raise ConnectionError('The display is not connected')
        key = self.info[name].key
        if name == 'screen':
            self.client.switch_command(key, bool(value))
        elif name == 'brightness':
            self.client.number_command(key, float(min(100, max(10, round(value)))))
        else:
            if value not in self.options():
                raise ValueError('Unknown display mode')
            self.client.select_command(key, value)

    def notify(self):
        for listener in tuple(self.listeners):
            listener()
