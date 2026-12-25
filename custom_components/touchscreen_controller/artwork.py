"""Album artwork for the display's Music page.

Home Assistant fetches the playing speaker's image through the media player entity,
crops it square and sends it as raw RGB565 in bounded chunks. The display keeps one
image, keyed by module and speaker, and shows it only when that speaker is on screen.
"""
import io
import json

ACTION = 'controller_artwork_v1'
SIZE = 120
CHUNK = 6000  # hex characters per call; the display rejects larger chunks


def rgb565(data, size=SIZE):
    from PIL import Image, ImageOps
    image = ImageOps.fit(Image.open(io.BytesIO(data)).convert('RGB'), (size, size))
    out = bytearray()
    for r, g, b in image.getdata():
        value = ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)
        out += bytes((value & 255, value >> 8))
    return bytes(out)


async def fetch(hass, entity_id):
    """Return RGB565 artwork for a media player, or None when it has none or Pillow is missing."""
    component = hass.data.get('media_player')
    entity = component.get_entity(entity_id) if component is not None and hasattr(component, 'get_entity') else None
    if entity is None:
        return None
    try:
        data, _ = await entity.async_get_media_image()
        return await hass.async_add_executor_job(rgb565, data) if data else None
    except Exception:  # Artwork is decorative; any fetch or decode failure just leaves it out.
        return None


def wanted(design, config, states):
    """One (key, entity, picture) per Music module: the playing speaker, else the first assigned one."""
    from .controls import binding, descriptors
    result = []
    for module in (design or {}).get('modules', []):
        if module.get('type') != 'music' or not module.get('enabled'):
            continue
        # A Music module with one bound speaker and no item list is the display's "primary" target.
        targets = [(item['id'], binding(config, module, item['id'])) for item in descriptors(module) or [{'id': 'primary'}]]
        targets = [(target, entity, states(entity)) for target, entity in targets if entity]
        if not targets:
            continue
        playing = [t for t in targets if t[2] is not None and t[2].state == 'playing']
        target, entity, state = (playing or targets)[0]
        picture = state.attributes.get('entity_picture') if state is not None and state.state in ('playing', 'paused') else None
        result.append((module['id'] + '/' + target, entity, picture))
    return result


def chunks(key, pixels):
    """Service payloads for one image; an empty image clears the display's artwork."""
    if not pixels:
        return [json.dumps({'key': key, 'offset': 0, 'total': 0, 'data': ''}, separators=(',', ':'))]
    text = pixels.hex()
    return [json.dumps({'key': key, 'offset': offset // 2, 'total': len(pixels), 'data': text[offset:offset + CHUNK]},
                       separators=(',', ':')) for offset in range(0, len(text), CHUNK)]
