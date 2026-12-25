"""Direct local lighting integration; no core ESPHome runtime access."""
from datetime import timedelta
import asyncio
import logging

_LOGGER = logging.getLogger(__name__)
from aioesphomeapi.core import InvalidEncryptionKeyAPIError
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers.event import async_track_state_change_event, async_track_time_interval
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import issue_registry as ir
from .protocol import DOMAIN, SLOTS, light_slots, Router
from .direct import DirectLink
from .design import design_from_config
from .controls import binding,descriptors

PLATFORMS = ['update', 'switch', 'number', 'select', 'binary_sensor']
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

async def async_setup(hass, config):
    from .designer import async_setup_designer
    await async_setup_designer(hass)
    from .screen_services import async_setup_services
    await async_setup_services(hass)
    return True

async def async_setup_entry(hass, entry):
    config = dict(entry.data) | dict(entry.options)
    from .rooms import scene_rooms
    config['_scene_rooms']=scene_rooms(hass,config)
    config['_timer_finished']=set()
    config['_environment']={}
    config['_music_library']=hass.data.setdefault(DOMAIN,{}).setdefault('music_library',{})
    config['time_zone'] = getattr(getattr(hass, 'config', None), 'time_zone', 'UTC')
    config['_country'] = getattr(getattr(hass, 'config', None), 'country', None)
    config['_celsius'] = getattr(getattr(getattr(hass, 'config', None), 'units', None), 'temperature_unit', '') == '°C'
    from .artwork import fetch as fetch_artwork
    config['_artwork']=lambda entity: fetch_artwork(hass, entity)
    def sun_minutes(now):
        from homeassistant.helpers.sun import get_astral_event_date
        out={}
        for key,event in (('sunrise_minute','sunrise'),('sunset_minute','sunset')):
            moment=get_astral_event_date(hass,event,now.date())
            if moment is not None:
                moment=moment.astimezone(now.tzinfo);out[key]=moment.hour*60+moment.minute
        return out
    config['_sun']=sun_minutes
    async def call(domain, service, data):
        await hass.services.async_call(domain, service, data, blocking=True)
    link = DirectLink(config, Router(config, hass.states.get, call), hass.async_create_task)
    try:
        await link.connect()
    except InvalidEncryptionKeyAPIError as err:
        raise ConfigEntryAuthFailed('This display was reset and needs pairing again') from err
    except Exception as err:
        raise ConfigEntryNotReady('Cannot establish compatible authenticated controller connection') from err
    # Bind legacy entries only after authenticating their already-configured host.
    # Never learn the initial identity from a newly advertised address.
    if not entry.data.get('expected_mac'):
        hass.config_entries.async_update_entry(entry,data=dict(entry.data,expected_mac=link.peer_mac))
    dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, config['display_id'])},
        name=entry.title,
        manufacturer='Touchscreen Controller',
        model='Direct lighting controller',
    )
    hass.data.setdefault(DOMAIN, {}).setdefault("links", {})[entry.entry_id] = link
    from .environment import refresh_environment
    async def environment_tick(_=None):
        await refresh_environment(hass,config)
    environment_task=hass.async_create_task(environment_tick())
    stopped = False
    lifecycle_lock = asyncio.Lock()
    async def tick(_=None):
        async with lifecycle_lock:
            if not stopped:
                await refresh()
    last_reconnect_error = None
    async def refresh():
        nonlocal last_reconnect_error
        try:
            if link.ready:
                await link.sync()
            else:
                await link.connect()
            last_reconnect_error = None
        except Exception as err:
            if isinstance(err, InvalidEncryptionKeyAPIError):
                entry.async_start_reauth(hass)
            failure = type(err).__name__
            if failure != last_reconnect_error:
                _LOGGER.warning("Display connection refresh failed (%s)", failure)
                last_reconnect_error = failure
            await link.disconnected(False)
            await link.client.disconnect()
    removers = [async_track_state_change_event(hass, list({e for room in config.get('room_bindings',{}).values() for e in room['entities']} | {config[s] for s in light_slots(config) if config.get(s)} | {v for v in config.get('module_bindings', {}).values() if v} | {v for v in config.get('reading_bindings', {}).values() if v} | {v for targets in config.get('control_bindings', {}).values() for v in targets.values() if v}), tick),
                async_track_time_interval(hass, tick, timedelta(seconds=10))]
    removers.append(async_track_time_interval(hass,environment_tick,timedelta(minutes=15)))
    from .touch_report import watch as watch_touch
    removers.append(watch_touch(hass,entry,link.screen,ir))
    async def timer_finished(event):
        entity=event.data.get('entity_id')
        assigned={binding(config,m,item['id']) for m in design_from_config(config)['modules'] if m['type']=='timer' for item in (descriptors(m) or [{'id':'primary'}])}
        if entity in assigned:
            config['_timer_finished'].add(entity)
            await tick()
    if getattr(hass,'bus',None):
        removers.append(hass.bus.async_listen('timer.finished',timer_finished))
    async def stop():
        nonlocal stopped
        stopped = True
        environment_task.cancel()
        hass.data[DOMAIN]["links"].pop(entry.entry_id, None)
        for remove in removers:
            remove()
        async with lifecycle_lock:
            await link.stop()
    entry.runtime_data = stop
    entry.async_on_unload(entry.add_update_listener(_options_updated))
    await hass.config_entries.async_forward_entry_setups(entry,PLATFORMS)
    return True

async def _options_updated(hass, entry):
    await hass.config_entries.async_reload(entry.entry_id)

async def async_unload_entry(hass, entry):
    unloaded=await hass.config_entries.async_unload_platforms(entry,PLATFORMS)
    if unloaded:await entry.runtime_data()
    return unloaded
