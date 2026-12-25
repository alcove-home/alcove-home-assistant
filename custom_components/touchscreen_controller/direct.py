"""Integration-owned public ESPHome native API transport."""
import asyncio
import base64
import binascii
import json
from uuid import uuid4
from aioesphomeapi import APIClient, UserServiceArgType
from .protocol import SLOTS, light_slots
from .discovery import normalize_mac, authenticated_model, firmware_target
from .design import clock_24h, design_from_config, design_payload
from .context import context_snapshot
from .firmware import FirmwareTransfer, ACTION as FIRMWARE_ACTION, EVENT as FIRMWARE_EVENT
from .controls import control_snapshot
from . import artwork
from .screen import ScreenControls
import time
from datetime import datetime
from zoneinfo import ZoneInfo

ACTION = "controller_frame_v1"
EVENT = "esphome.controller_command_v1"
DESIGN_ACTION = "controller_design_v6"
DESIGN_VERSION = 6
CONTEXT_ACTION = "controller_context_v2"
ACK_EVENT = "esphome.controller_design_ack_v6"
REJECT_REASONS = ('invalid_design', 'too_large')
# Displays whose last connection attempt failed. Home Assistant retries an offline
# display every few seconds, and setup retries make a new DirectLink each time, so
# this lives here: the library logs the first failure and stays quiet until it connects.
_FAILING = set()

class DirectLink:
    def __init__(self, config, router, spawn, client=None):
        if client is None:
            try:
                key = base64.b64decode(config.get('noise_psk', ''), validate=True)
            except (ValueError, binascii.Error) as err:
                raise ValueError('Invalid encryption key') from err
            if len(key) != 32 or not any(key):
                raise ValueError('A nonzero 32-byte encryption key is required')
        self.router, self.spawn = router, spawn
        self._client_factory = None if client is not None else lambda: APIClient(config['host'], 6053, '', noise_psk=config['noise_psk'], expected_name=config['display_id'])
        self.client = client or self._client_factory()
        self._connect_started = False
        self.config = dict(config)
        self.legacy_design = config.get('design', {}).get('schema') == 1
        self.design = design_from_config(config) if config.get('design', {}).get('schema') == 2 else None
        self.time_zone = ZoneInfo(config.get('time_zone', 'UTC'))
        self.revision = config.get('design_revision', '')
        self.applied_revision = None
        self.rejected_revision = None
        self.reject_reason = None
        self.design_service = None
        self.design_chunk_service = None
        self.artwork_service = None
        self.artwork_sent = {}
        self.design_too_large = False
        self.sent_at = None
        self.ready = False
        self.lock = asyncio.Lock()
        self.sync_lock = asyncio.Lock()
        self.tasks = set()
        self.peer_mac = None
        self.firmware = FirmwareTransfer(self)
        self.screen = ScreenControls()

    async def connect(self):
        if self._connect_started and self._client_factory is not None:
            previous = self.client
            self.client = self._client_factory()
            await previous.disconnect()
        self._connect_started = True
        client = self.client
        async def on_stop(expected):
            if self.client is client:
                await self.disconnected(expected)
        try:
            await client.connect(login=True, on_stop=on_stop, log_errors=self._quiet_key() not in _FAILING)
            info=await self.client.device_info()
            self.peer_mac=normalize_mac(info.mac_address)
            self.firmware.installed_version=getattr(info,"project_version",None)
            if authenticated_model(info)!=self.config.get('hardware_model','bedroom_p4'):
                raise ValueError('Authenticated controller hardware profile changed')
            self.firmware.target=firmware_target(info)
            if self.config.get('expected_mac') and self.peer_mac!=normalize_mac(self.config['expected_mac']):
                raise ValueError('Authenticated controller identity changed')
            entities, services = await self.client.list_entities_services()
            matches = [s for s in services if s.name == ACTION and len(s.args) == 1 and s.args[0].name == 'payload' and s.args[0].type == UserServiceArgType.STRING]
            if len(matches) != 1:
                raise ValueError('Unsupported controller protocol: controller_frame_v1 required')
            self.service = matches[0]
            self.config.setdefault('expected_mac',self.peer_mac)
            design_services = [s for s in services if s.name == DESIGN_ACTION and len(s.args) == 1 and s.args[0].name == 'payload' and s.args[0].type == UserServiceArgType.STRING]
            firmware_services=[s for s in services if s.name==FIRMWARE_ACTION and len(s.args)==1 and s.args[0].name=='payload' and s.args[0].type==UserServiceArgType.STRING]
            self.firmware.service=firmware_services[0] if len(firmware_services)==1 else None
            self.design_service = design_services[0] if len(design_services) == 1 else None
            chunks = [s for s in services if s.name == 'controller_design_chunk_v6' and len(s.args)==1 and s.args[0].name=='payload' and s.args[0].type==UserServiceArgType.STRING]
            self.design_chunk_service = chunks[0] if len(chunks)==1 else None
            pictures = [s for s in services if s.name == artwork.ACTION and len(s.args)==1 and s.args[0].name=='payload' and s.args[0].type==UserServiceArgType.STRING]
            self.artwork_service = pictures[0] if len(pictures)==1 else None
            self.artwork_sent = {}
            self.design_too_large = False
            context_services = [s for s in services if s.name == CONTEXT_ACTION and len(s.args) == 1 and s.args[0].name == 'payload' and s.args[0].type == UserServiceArgType.STRING]
            self.context_service = context_services[0] if len(context_services) == 1 else None
            if self.context_service is None:
                self.design_service = None
            self.applied_revision = None
            self.rejected_revision = None
            self.reject_reason = None
            self.sent_at = None
            self.router.token = uuid4().hex
            self.router.seen.clear()
            self.client.subscribe_service_calls(self.receive)
            if self.screen.bind(self.client, entities):
                self.client.subscribe_states(self.screen.receive)
            self.ready = True
            _FAILING.discard(self._quiet_key())
            await self.sync()
        except Exception:
            if not self.ready:
                _FAILING.add(self._quiet_key())
            self.ready = False
            self.screen.disconnected()
            await self.client.disconnect()
            raise

    def _quiet_key(self):
        return self.config.get('display_id') or self.config.get('host') or id(self)

    async def disconnected(self, expected):
        self.firmware.disconnected()
        self.screen.disconnected()
        self.ready = False
        self.applied_revision = None
        self.sent_at = None
        self.router.token = uuid4().hex

    @property
    def apply_status(self):
        if self.design_too_large:return 'firmware_update_required'
        if self.legacy_design:
            return 'migration_required'
        if self.design is None:
            return 'not_saved'
        if self.ready and self.design_service is None:
            return 'firmware_update_required'
        if not self.ready:
            return 'saved_waiting_for_display'
        if self.applied_revision == self.revision:
            return 'applied'
        if self.rejected_revision == self.revision:
            return 'rejected_by_display'
        if self.sent_at is not None and time.monotonic() - self.sent_at < 15:
            return 'sending'
        return 'saved_waiting_for_display'

    def receive(self, request):
        if self.ready and request.is_event and request.service==FIRMWARE_EVENT and not request.data_template and not request.variables:
            self.firmware.receive(request.data.get("payload",""));return
        if self.ready and request.is_event and request.service == ACK_EVENT and not request.data_template and not request.variables:
            try:
                payload = request.data.get('payload', '')
                ack = json.loads(payload) if len(payload) <= 512 else None
            except (ValueError, TypeError):
                return
            if isinstance(ack, dict) and ack.get('v') == DESIGN_VERSION and ack.get('token') == self.router.token and ack.get('revision') == self.revision and self.sent_at is not None:
                if ack.get('status') == 'applied':
                    self.applied_revision = self.revision
                elif ack.get('status') == 'rejected' and self.applied_revision != self.revision:
                    # Stop resending until reconnect; the display will not apply this revision.
                    self.rejected_revision = self.revision
                    self.reject_reason = ack.get('reason') if ack.get('reason') in REJECT_REASONS else 'invalid_design'
            return
        if self.ready and request.is_event and request.service == EVENT and not request.data_template and not request.variables:
            task = self.spawn(self.command(request.data.get('payload', '')))
            self.tasks.add(task)
            task.add_done_callback(self.tasks.discard)

    async def command(self, payload):
        async with self.lock:
            if self.ready:
                await self.router.command(payload)
                await self.sync()

    async def sync(self):
        async with self.sync_lock:
            await self._sync()

    async def _sync(self):
        if self.ready:
            if self.design is not None and self.design_service is not None and self.applied_revision != self.revision and self.rejected_revision != self.revision:
                if self.sent_at is None:
                    self.sent_at = time.monotonic()
                payload=json.dumps({'v':DESIGN_VERSION,'revision':self.revision,'token':self.router.token,'design':design_payload(self.design)},ensure_ascii=True,separators=(',',':'))
                self.design_too_large=len(payload)>65536 or (len(payload)>30000 and self.design_chunk_service is None)
                if not self.design_too_large and self.design_chunk_service is not None and len(payload)>4096:
                    transfer=uuid4().hex
                    for offset in range(0,len(payload),4096):
                        await self.client.execute_service(self.design_chunk_service,{'payload':json.dumps({'transfer':transfer,'offset':offset,'total':len(payload),'data':payload[offset:offset+4096]},separators=(',',':'))})
                elif not self.design_too_large:
                    await self.client.execute_service(self.design_service, {'payload':payload})
            for slot in light_slots(self.config):
                await self.client.execute_service(self.service, {'payload': json.dumps({'slot': slot, **self.router.snapshot(slot), **self.clock()})})
            if self.context_service is not None:
                context_design = self.design if self.design is not None else design_from_config(self.config)
                await self.client.execute_service(self.context_service, {'payload': json.dumps({**self.clock(), **self.sun(), **context_snapshot(context_design,self.config,self.router.states), 'v':2, 'controls':control_snapshot(context_design,self.config,self.router.states), 'result':self.router.modules.snapshot(), 'token':self.router.token},ensure_ascii=False,separators=(',',':'))})
                await self.send_artwork(context_design)

    async def send_artwork(self, design):
        fetch = self.config.get('_artwork')
        if self.artwork_service is None or fetch is None:
            return
        for key, entity, picture in artwork.wanted(design, self.config, self.router.states):
            if self.artwork_sent.get(key, False) == picture:
                continue
            self.artwork_sent[key] = picture
            pixels = await fetch(entity) if picture else None
            for payload in artwork.chunks(key, pixels):
                await self.client.execute_service(self.artwork_service, {'payload': payload})

    def sun(self):
        """Today's sunrise and sunset as minutes of the local day, for the evening limit. Empty where unknown."""
        sun = self.config.get('_sun')
        if sun is None:
            return {}
        try:
            return sun(datetime.now(self.time_zone))
        except Exception:
            return {}

    def clock(self):
        now = datetime.now(self.time_zone)
        h24=clock_24h(self.design if self.design is not None else design_from_config(self.config),self.config.get('_country'))
        return {'epoch':int(now.timestamp()),'minute_of_day':now.hour*60+now.minute, 'clock': now.strftime('%H:%M') if h24 else now.strftime('%I:%M').lstrip('0'), 'date': now.strftime('%A, %B %d').replace(' 0', ' ')}

    async def stop(self):
        self.ready = False
        self.screen.disconnected()
        self.applied_revision = None
        self.sent_at = None
        self.router.token = uuid4().hex
        for task in tuple(self.tasks):
            task.cancel()
        await asyncio.gather(*self.tasks, return_exceptions=True)
        await self.client.disconnect()
