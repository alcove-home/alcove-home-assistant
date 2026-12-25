"""HA-side room discovery; registry IDs and member entities never enter firmware design."""
from types import SimpleNamespace
import math


def discover_rooms(hass):
    from homeassistant.helpers import area_registry as ar, entity_registry as er, device_registry as dr
    areas = ar.async_get(hass)
    entities = er.async_get(hass)
    devices = dr.async_get(hass)
    effective_area = getattr(er, "async_get_effective_area_id", None)
    states = list(hass.states.async_all())
    assignments = {}
    for state in states:
        entry = entities.async_get(state.entity_id)
        if entry and not entry.disabled_by and not entry.hidden_by:
            if callable(effective_area):
                assignments[state.entity_id] = effective_area(hass, entry)
            else:
                # Older HA releases expose the public registry fields but not
                # the convenience helper. Explicit entity area takes precedence.
                device = devices.async_get(entry.device_id) if entry.device_id else None
                assignments[state.entity_id] = entry.area_id or (device.area_id if device else None)
    rooms = []
    for area in areas.async_list_areas():
        lights = sorted(s.entity_id for s in states if s.entity_id.startswith('light.') and assignments.get(s.entity_id) == area.id)
        # Prefer an existing complete room group to avoid duplicate group/member commands.
        groups = [s for s in states if s.entity_id in lights and isinstance(s.attributes.get('entity_id'), list) and set(lights)-{s.entity_id} <= set(s.attributes['entity_id'])]
        if len(groups) == 1:
            lights = [groups[0].entity_id]
        scenes = []
        for state in states:
            if not state.entity_id.startswith('scene.'):
                continue
            members = state.attributes.get('entity_id', [])
            if not isinstance(members, (list, tuple)):
                members = []
            # Scenes belong by explicit area, or by affected light membership; never by name.
            if assignments.get(state.entity_id) == area.id or any(assignments.get(e) == area.id for e in members if isinstance(e, str) and e.startswith('light.')):
                scenes.append({'entity_id':state.entity_id, 'label':str(state.attributes.get('friendly_name') or state.entity_id)})
        rooms.append({'id':area.id, 'name':area.name, 'lights':lights, 'scenes':sorted(scenes,key=lambda x:x['label'].casefold())})
    return sorted(rooms,key=lambda x:x['name'].casefold())


def room_state(config, slot, states):
    room = config.get('room_bindings', {}).get(slot)
    if not room:
        return states(config.get(slot)) if config.get(slot) else None
    members = [s for e in room['entities'] if (s := states(e)) and s.state in ('on','off')]
    available = bool(members)
    on = [s for s in members if s and s.state == 'on']
    # A room dims if any light can; an on/off light in it just stays as it is while dimming.
    dimmable = available and any(can_dim(s) for s in members)
    brightness = [s.attributes.get('brightness') for s in on if can_dim(s)]
    brightness = [v for v in brightness if type(v) in (int,float) and math.isfinite(v)]
    colors = [c for c in (light_color(s) for s in on) if c]
    attributes = {'friendly_name':room['name'], 'supported_color_modes':['brightness'] if dimmable else ['onoff'], 'brightness':round(sum(brightness)/len(brightness)) if brightness else 0}
    if colors:
        attributes['rgb_color'] = [round(sum(c[i] for c in colors)/len(colors)) for i in range(3)]
    return SimpleNamespace(state=('on' if on else 'off') if available else 'unavailable', attributes=attributes)


def can_dim(state):
    return bool(set(state.attributes.get('supported_color_modes') or []) - {'onoff','unknown'})


def light_color(state):
    """The colour a light is showing, as three 0-255 numbers, or None when it reports none."""
    value = state.attributes.get('rgb_color')
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        return None
    if not all(type(v) in (int, float) and math.isfinite(v) and 0 <= v <= 255 for v in value):
        return None
    return tuple(value)


def discover_media(hass):
    """Human room/system labels for ambiguous media-player choices in Designer."""
    from homeassistant.helpers import area_registry as ar, entity_registry as er, device_registry as dr
    areas, entities, devices = ar.async_get(hass), er.async_get(hass), dr.async_get(hass)
    effective_area = getattr(er, 'async_get_effective_area_id', None)
    systems={'sonos':'Sonos','music_assistant':'Music Assistant','cast':'Google Cast','spotify':'Spotify','apple_tv':'Apple TV','samsungtv':'Samsung TV','samsungtv_smart':'Samsung TV','heos':'HEOS','dlna_dmr':'DLNA','universal':'Combined player','alexa_media':'Alexa','airplay':'AirPlay'}
    result={}
    for state in hass.states.async_all('media_player'):
        entry=entities.async_get(state.entity_id)
        if entry and (entry.disabled_by or entry.hidden_by):continue
        device=devices.async_get(entry.device_id) if entry and entry.device_id else None
        area_id=effective_area(hass,entry) if entry and callable(effective_area) else (entry.area_id or (device.area_id if device else None)) if entry else None
        area=areas.async_get_area(area_id) if area_id else None
        platform=getattr(entry,'platform','') if entry else ''
        result[state.entity_id]={'area':area.name if area else '', 'source':systems.get(platform,platform.replace('_',' ').title()) if platform else 'Home Assistant'}
    return result


def scene_rooms(hass,config):
    """Associate legacy scene selections with their HA area and configured room slot."""
    if not config.get('room_bindings'):return {}
    if not any(m.get('scenes') for m in config.get('design',{}).get('modules',[])):return {}
    result={}
    for room in discover_rooms(hass):
        slots=[slot for slot,binding in config.get('room_bindings',{}).items() if binding.get('id')==room['id']]
        if slots:
            for scene in room['scenes']:result[scene['entity_id']]=slots[0]
    return result
