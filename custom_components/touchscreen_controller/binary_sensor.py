"""Touch problem: the Waveshare display started without working touch. Only that firmware line has it."""
from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.const import EntityCategory
from .protocol import DOMAIN
from .touch_report import WAVESHARE
PARALLEL_UPDATES=0

async def async_setup_entry(hass,entry,async_add_entities):
 link=hass.data[DOMAIN]['links'][entry.entry_id]
 if link.firmware.target==WAVESHARE:async_add_entities([AlcoveTouchProblem(entry,link)])

class AlcoveTouchProblem(BinarySensorEntity):
 _attr_has_entity_name=True
 _attr_should_poll=False
 _attr_name='Touch problem'
 _attr_device_class=BinarySensorDeviceClass.PROBLEM
 _attr_entity_category=EntityCategory.DIAGNOSTIC

 def __init__(self,entry,link):
  self.screen=link.screen
  self._attr_unique_id=entry.entry_id+'_touch_problem'
  self._attr_device_info={'identifiers':{(DOMAIN,link.config['display_id'])}}
 @property
 def available(self):return self.screen.available('touch')
 @property
 def is_on(self):return self.screen.states.get('touch')
 async def async_added_to_hass(self):
  await super().async_added_to_hass();self.screen.listeners.add(self.async_write_ha_state)
 async def async_will_remove_from_hass(self):
  self.screen.listeners.discard(self.async_write_ha_state);await super().async_will_remove_from_hass()
