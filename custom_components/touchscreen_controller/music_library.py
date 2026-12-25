"""Read Sonos Favorites through HA's public browse service; never trust device URIs."""
import asyncio
import hashlib
import time

def short(value,limit):
 return str(value).encode()[:limit].decode('utf-8',errors='ignore')

async def refresh_favorites(hass,entity,cache,force=False):
 from homeassistant.helpers import entity_registry as er
 entry=er.async_get(hass).async_get(entity)
 if not entry or entry.platform!='sonos':return {}
 old=cache.get(entity,{})
 if not force and time.monotonic()-old.get('received',0)<300:return old.get('items',{})
 async def browse(kind,identity):
  result=await hass.services.async_call('media_player','browse_media',{'entity_id':entity,'media_content_type':kind,'media_content_id':identity},blocking=True,return_response=True)
  value=(result or {}).get(entity,{})
  if callable(getattr(value,'as_dict',None)):value=value.as_dict()
  if isinstance(value,dict) and 'media' in value:value=value['media']
  return value if isinstance(value,dict) else {}
 try:
  async with asyncio.timeout(20):
   root=await browse('favorites','');children=list(root.get('children') or [])
   for folder in list(children)[:8]:
    if folder.get('media_content_type')=='favorites_folder':children.extend((await browse('favorites_folder',folder['media_content_id'])).get('children') or [])
   items={}
   for row in children:
    identity=row.get('media_content_id')
    if row.get('can_play') and row.get('media_content_type')=='favorite_item_id' and isinstance(identity,str) and len(identity)<=256:
     # A stable suffix distinguishes duplicate/truncated favorite names.
     title=str(row.get('title') or 'Favorite');label=short(title,40)
     if label in items or len(title.encode())>40:label=short(title,34)+' '+hashlib.sha256(identity.encode()).hexdigest()[:4]
     items[label]={'media_content_id':identity,'media_content_type':'favorite_item_id'}
     if len(items)==12:break
  cache[entity]={'received':time.monotonic(),'items':items};return items
 except Exception:
  cache.pop(entity,None);return {}

def favorites(config,entity):
 value=config.get('_music_library',{}).get(entity,{})
 return value.get('items',{}) if time.monotonic()-value.get('received',0)<900 else {}
