"""Admin-only native HA panel and public WebSocket endpoints."""
from pathlib import Path
from uuid import uuid4
import asyncio
try:
    import probatio as vol
except ImportError:
    import voluptuous as vol
from homeassistant.components import panel_custom, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.exceptions import Unauthorized
from homeassistant.helpers import device_registry as dr
from .protocol import DOMAIN, SLOTS, light_slots, validate_config
from .rooms import discover_rooms, discover_media, scene_rooms
from .modules import DOMAINS
from .controls import binding,descriptors
from .design import KINDS, SPEC, design_from_config, evening_supported, interface_options_supported, rotation_options, rotation_supported, uses_interface_options, validate_design, tiles_over_capacity


def public_entry(hass, entry):
    config = dict(entry.data) | dict(entry.options)
    config['_scene_rooms']=scene_rooms(hass,config)
    link = hass.data.get(DOMAIN, {}).get('links', {}).get(entry.entry_id)
    device=dr.async_get(hass).async_get_device(identifiers={(DOMAIN,config['display_id'])})
    title=(getattr(device,'name_by_user',None) or entry.title)
    return {'entry_id': entry.entry_id, 'title': title, 'connected':bool(getattr(link,'ready',False)),
            'revision': config.get('design_revision', ''),
            'design': design_from_config(config),
            'rotation_options': rotation_options(config.get('hardware_model','bedroom_p4'),getattr(getattr(link,'firmware',None),'installed_version',None)),
            'interface_options': interface_options_supported(getattr(getattr(link,'firmware',None),'installed_version',None)),
            'evening_option': evening_supported(getattr(getattr(link,'firmware',None),'installed_version',None)),
            'bindings': {s: config.get(s,'') for s in light_slots(config)},
            'module_bindings': dict(config.get('module_bindings', {})),
            'reading_bindings': dict(config.get('reading_bindings', {})),
            'room_bindings': dict(config.get('room_bindings', {})),
            'tide_locations':dict(config.get('tide_locations',{})),
            'environment':dict(getattr(link,'config',{}).get('_environment',{})),
            'music_sources': dict(config.get('music_sources', {})),
            'control_bindings': dict(config.get('control_bindings', {})),
            'needs_migration': config.get('design', {}).get('schema') != 2 and bool(config.get('design') or any(config.get(slot) for slot in SLOTS)),
            'layout_migrated':tiles_over_capacity(config.get('design')),
            'finished_timers': [{'module':m['id'],'target':item['id']} for m in design_from_config(config)['modules'] if m['type']=='timer' for item in (descriptors(m) or [{'id':'primary'}]) if binding(config,m,item['id']) in getattr(link,'config',{}).get('_timer_finished',set())],
            'status': link.apply_status if link else 'saved_waiting_for_display',
            'reject_reason': getattr(link,'reject_reason',None) if link and link.apply_status=='rejected_by_display' else None}


async def async_setup_designer(hass):
    data = hass.data.setdefault(DOMAIN, {})
    if data.get('designer_registered'):
        return
    await hass.http.async_register_static_paths([StaticPathConfig(
        '/touchscreen-controller/designer.js',
        str(Path(__file__).parent / 'frontend' / 'designer.js'), False), StaticPathConfig(
        '/touchscreen-controller/assets', str(Path(__file__).parent / 'frontend' / 'assets'), True)])
    await panel_custom.async_register_panel(
        hass, frontend_url_path='touchscreen-controller',
        webcomponent_name='touchscreen-designer', sidebar_title='Display Designer',
        sidebar_icon='mdi:monitor-dashboard',
        module_url=f"/touchscreen-controller/designer.js?v={SPEC['editor_version']}", require_admin=True,
        config_panel_domain=DOMAIN)
    websocket_api.async_register_command(hass, ws_list)
    websocket_api.async_register_command(hass, ws_save)
    websocket_api.async_register_command(hass, ws_tides)
    websocket_api.async_register_command(hass, ws_music_library)
    data['designer_registered'] = True
    data['save_lock'] = asyncio.Lock()


@websocket_api.websocket_command({vol.Required('type'): DOMAIN + '/designer/list'})
@websocket_api.async_response
async def ws_list(hass, connection, msg):
    if connection.user is None or not connection.user.is_admin:
        raise Unauthorized
    entries = hass.config_entries.async_entries(DOMAIN)
    connection.send_result(msg['id'], {'spec': SPEC, 'rooms': discover_rooms(hass), 'media_catalog': discover_media(hass), 'displays': [public_entry(hass, e) for e in entries]})


@websocket_api.websocket_command({
    vol.Required('type'): DOMAIN + '/designer/save',
    vol.Required('entry_id'): str, vol.Required('expected_revision'): str,
    vol.Required('design'): dict, vol.Required('bindings'): dict,
    vol.Optional('control_bindings', default={}): dict,
    vol.Optional('room_bindings', default={}): dict,
    vol.Optional('music_sources', default={}): dict,
    vol.Optional('tide_locations', default={}): dict,
    vol.Optional('module_bindings', default={}): dict, vol.Optional('reading_bindings', default={}): dict})
@websocket_api.async_response
async def ws_save(hass, connection, msg):
    if connection.user is None or not connection.user.is_admin:
        raise Unauthorized
    async with hass.data[DOMAIN]['save_lock']:
        entry = hass.config_entries.async_get_entry(msg['entry_id'])
        if entry is None or entry.domain != DOMAIN:
            connection.send_error(msg['id'], 'not_found', 'Display not found')
            return
        config = dict(entry.data) | dict(entry.options)
        if config.get('design_revision', '') != msg['expected_revision']:
            connection.send_error(msg['id'], 'conflict', 'Design changed in another session. Reload before saving.')
            return
        try:
            design = validate_design(msg['design'])
            current=design_from_config(config)
            if design['model']!=current['model'] or design['orientation']!=current['orientation']:
                raise ValueError('Design does not match this display hardware')
            link = hass.data.get(DOMAIN, {}).get('links', {}).get(entry.entry_id)
            if design['rotation']!=current['rotation'] and not rotation_supported(getattr(getattr(link,'firmware',None),'installed_version',None),design['rotation']):
                raise ValueError('Update this display’s firmware before using this rotation')
            if design['behavior']['evening_enabled'] and not evening_supported(getattr(getattr(link,'firmware',None),'installed_version',None)):
                raise ValueError('Update this display’s firmware before using the evening limit')
            if uses_interface_options(design) and not interface_options_supported(getattr(getattr(link,'firmware',None),'installed_version',None)):
                raise ValueError('Update this display’s firmware before using Large text or changing Return to Home')
            bindings = dict(msg['bindings'])
            if set(bindings) != {s['id'] for s in design['slots']}:
                raise ValueError('Invalid lighting assignment fields')
            if any(not isinstance(entity,str) for entity in bindings.values()):
                raise ValueError('Invalid lighting assignment')
            active_slots = {slot for module in design['modules'] if module['type']=='lighting' and module['enabled'] for slot in module['slots']} & {slot['id'] for slot in design['slots'] if slot['enabled']}
            module_bindings = dict(msg.get('module_bindings', {}))
            for module in design['modules']:
                if descriptors(module):module_bindings.pop(module['id'],None)
            reading_bindings = msg.get('reading_bindings', {})
            enabled_modules = {m['id'] for m in design['modules'] if m['enabled']}
            enabled_readings = {r['id'] for r in design['readings'] if r['enabled']}
            expected = {m['id']: DOMAINS.get(m['type'],[KINDS[m['type']]]) for m in design['modules'] if KINDS[m['type']]}
            if set(module_bindings) - set(expected) or set(reading_bindings) - {r['id'] for r in design['readings']}:
                raise ValueError('Binding does not belong to this design')
            for identity, entity in module_bindings.items():
                if not isinstance(entity,str) or (entity and (entity.split('.',1)[0] not in expected[identity] or (identity in enabled_modules and hass.states.get(entity) is None))):
                    raise ValueError('Select an existing entity of the module type')
            for identity,entity in reading_bindings.items():
                if not isinstance(entity,str) or (identity in enabled_readings and entity and hass.states.get(entity) is None):
                    raise ValueError('Select an existing entity for each reading')
            control_bindings = msg.get('control_bindings', {})
            expected_controls = {m['id']:{item['id']:(['scene'] if m['type']=='lighting' else DOMAINS[m['type']]) for item in m.get('scenes' if m['type']=='lighting' else 'devices' if m['type']=='climate' else 'items', [])} for m in design['modules']}
            if set(control_bindings)-set(expected_controls): raise ValueError('Unknown control module')
            for mid, targets in control_bindings.items():
                if not isinstance(targets,dict) or set(targets)-set(expected_controls[mid]): raise ValueError('Unknown control target')
                for identity,entity in targets.items():
                    if not isinstance(entity,str) or (entity and (entity.split('.',1)[0] not in expected_controls[mid][identity] or (mid in enabled_modules and hass.states.get(entity) is None))): raise ValueError('Select an existing entity for this control')
            music_sources = {mid:dict(targets) for mid,targets in msg.get('music_sources', {}).items()}
            for module in design['modules']:
                if descriptors(module):music_sources.get(module['id'],{}).pop('primary',None)
            music_modules = {m['id']:m for m in design['modules'] if m['type']=='music'}
            if set(music_sources)-set(music_modules): raise ValueError('Unknown music module')
            for mid, targets in music_sources.items():
                module=music_modules[mid]
                allowed={item['id'] for item in module.get('items',[])} or {'primary'}
                if not isinstance(targets,dict) or set(targets)-allowed: raise ValueError('Unknown music player')
                for target, sources in targets.items():
                    entity=control_bindings.get(mid,{}).get(target) if target!='primary' else module_bindings.get(mid)
                    state=hass.states.get(entity) if entity else None
                    offered=state.attributes.get('source_list') if state else []
                    known=(offered if isinstance(offered,list) else [])+list(hass.data.get(DOMAIN,{}).get('music_library',{}).get(entity,{}).get('items',{}))
                    if not isinstance(sources,list) or len(sources)>12 or any(not isinstance(v,str) or (mid in enabled_modules and v not in known) for v in sources) or len(set(sources))!=len(sources): raise ValueError('Select sources currently offered by this player')
            from .environment import lookup_tides
            tide_locations={}
            allowed_tides={m['id'] for m in design['modules'] if m['type']=='tides'}
            if set(msg.get('tide_locations',{}))-allowed_tides:raise ValueError('Unknown tide module')
            for mid,location in msg.get('tide_locations',{}).items():
                if not isinstance(location,dict) or set(location)!={'zip','id','name'}:raise ValueError('Choose a tide station')
                prior=config.get('tide_locations',{}).get(mid)
                if location!=prior:
                    try:catalog=await lookup_tides(hass,location['zip'])
                    except Exception as err:raise ValueError('Could not verify tide station. Check your ZIP code and internet connection.') from err
                    station=next((s for s in catalog['stations'] if s['id']==location['id']),None)
                    if not station:raise ValueError('Choose a suggested NOAA station')
                    location={'zip':location['zip'],'id':station['id'],'name':station['name']}
                tide_locations[mid]=location
            room_bindings = msg.get('room_bindings', {})
            if set(room_bindings)-{s['id'] for s in design['slots']}: raise ValueError('Unknown room control')
            room_bindings = {slot:room for slot,room in room_bindings.items() if slot in active_slots}
            catalog = {room['id']:room for room in discover_rooms(hass)} if room_bindings else {}
            clean_rooms = {}
            for slot, room in room_bindings.items():
                if not isinstance(room,dict) or set(room)!={'id','name','entities'} or room.get('id') not in catalog: raise ValueError('Selected room is no longer available')
                current=catalog[room['id']]
                if not current['lights']: raise ValueError('Assign lights to this Area in Home Assistant before adding it.')
                # Rooms bind to the Area; membership always comes from HA, never the editor's snapshot.
                clean_rooms[slot]={'id':current['id'],'name':current['name'],'entities':current['lights']}
                bindings[slot]=current['lights'][0]
            errors = validate_config(config | bindings | {'design':design}, hass.states.get)
            if 'display_id' in errors:
                raise ValueError('Invalid display identity')
            # Empty lighting assignments are valid for a newly paired display.
            # Only configured, visible lighting controls need a live entity.
            if any(slot in errors and bindings[slot] for slot in active_slots):
                raise ValueError('Select an existing light for each assigned lighting control')
        except (ValueError, TypeError) as err:
            connection.send_error(msg['id'], 'invalid_design', str(err))
            return
        options = dict(entry.options) | bindings | {
            'design': design, 'design_revision': uuid4().hex,
            'tide_locations':tide_locations, 'music_sources': music_sources, 'room_bindings': clean_rooms, 'control_bindings': dict(control_bindings), 'module_bindings': dict(module_bindings), 'reading_bindings': dict(reading_bindings)}
        for slot in design['slots']:
            options[slot['id'] + '_label'] = slot['label']
        # Invalidate any old router before saved assignments can be applied.
        link = hass.data[DOMAIN].get('links', {}).get(entry.entry_id)
        if link:
            await link.stop()
        hass.config_entries.async_update_entry(entry, options=options)
        connection.send_result(msg['id'], {'revision': options['design_revision'],
                                          'status': 'saved_waiting_for_display', 'entry':public_entry(hass,entry)})


@websocket_api.websocket_command({vol.Required('type'):DOMAIN+'/designer/tides',vol.Required('zip'):str})
@websocket_api.async_response
async def ws_tides(hass,connection,msg):
    if connection.user is None or not connection.user.is_admin:raise Unauthorized
    from .environment import lookup_tides
    try:connection.send_result(msg['id'],await lookup_tides(hass,msg['zip']))
    except Exception:connection.send_error(msg['id'],'tide_lookup_failed','Could not find tide stations. Check the ZIP code and internet connection.')


@websocket_api.websocket_command({vol.Required('type'):DOMAIN+'/designer/music_library',vol.Required('entity_id'):str})
@websocket_api.async_response
async def ws_music_library(hass,connection,msg):
    if not connection.user.is_admin:raise Unauthorized()
    from .music_library import refresh_favorites
    cache=hass.data.setdefault(DOMAIN,{}).setdefault('music_library',{})
    items=await refresh_favorites(hass,msg['entity_id'],cache,force=True)
    connection.send_result(msg['id'],{'sources':list(items)})
