"""Customer firmware updates, independent of HACS integration updates."""
from datetime import timedelta
import asyncio
from homeassistant.components.update import UpdateEntity,UpdateEntityFeature,UpdateDeviceClass
from homeassistant.exceptions import HomeAssistantError
from .protocol import DOMAIN
from .firmware import load_catalog
SCAN_INTERVAL=timedelta(seconds=15)
PARALLEL_UPDATES=0
async def async_setup_entry(hass,entry,async_add_entities):
 link=hass.data[DOMAIN]['links'][entry.entry_id]
 store=hass.data[DOMAIN]
 async with store.setdefault('firmware_catalog_lock',asyncio.Lock()):
  try:
   if 'firmware_catalog'not in store:store['firmware_catalog']=await hass.async_add_executor_job(load_catalog)
   link.firmware.catalog=store['firmware_catalog']
  except (ValueError,OSError)as err:raise HomeAssistantError('Alcove firmware package verification failed')from err
 async_add_entities([AlcoveFirmwareUpdate(entry,link)],True)

class AlcoveFirmwareUpdate(UpdateEntity):
 _attr_has_entity_name=True
 _attr_name='Firmware'
 _attr_device_class=UpdateDeviceClass.FIRMWARE
 _attr_supported_features=UpdateEntityFeature.INSTALL|UpdateEntityFeature.PROGRESS|UpdateEntityFeature.RELEASE_NOTES
 def __init__(self,entry,link):
  self.link=link;self.manager=link.firmware;self._attr_unique_id=entry.entry_id+'_firmware';self._attr_device_info={'identifiers':{(DOMAIN,link.config['display_id'])}}
 @property
 def available(self):return self.manager.in_progress or(self.link.ready and self.manager.service is not None)
 @property
 def installed_version(self):return self.manager.installed_version
 @property
 def latest_version(self):return self.release.get('manifest',{}).get('version',self.installed_version)
 @property
 def release(self):return self.manager.catalog.get(self.manager.model(),{})
 @property
 def in_progress(self):return self.manager.in_progress
 @property
 def update_percentage(self):return self.manager.percentage
 @property
 def release_summary(self):return self.release.get('manifest',{}).get('notes','No verified release available.')
 @property
 def extra_state_attributes(self):return {'phase':self.manager.last.get('phase'),'last_error':self.manager.error,'wireless_setup_required':self.manager.service is None,'rollback_supported':self.manager.last.get('rollback_supported',False)}
 async def async_added_to_hass(self):
  await super().async_added_to_hass();self.manager.listener=self.async_write_ha_state
 async def async_will_remove_from_hass(self):
  self.manager.listener=None;await super().async_will_remove_from_hass()
 async def async_update(self):
  try:await self.manager.query()
  except (ValueError,ConnectionError,TimeoutError):pass
 async def async_install(self,version,backup,**kwargs):
  if version and version!=self.latest_version:raise HomeAssistantError('Only the verified packaged release can be installed')
  try:await self.manager.install()
  except Exception as err:raise HomeAssistantError(str(err))from err
 async def async_release_notes(self):return self.release_summary
