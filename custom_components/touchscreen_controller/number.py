"""Screen brightness, the same setting as the Brightness slider in the display Settings."""
from homeassistant.exceptions import HomeAssistantError
from .protocol import DOMAIN
from homeassistant.components.number import NumberEntity,NumberMode
PARALLEL_UPDATES=0

async def async_setup_entry(hass,entry,async_add_entities):
 async_add_entities([AlcoveBrightness(entry,hass.data[DOMAIN]['links'][entry.entry_id])])

class AlcoveBrightness(NumberEntity):
 _attr_has_entity_name=True
 _attr_should_poll=False
 _attr_name='Brightness'
 _attr_icon='mdi:brightness-6'
 _control='brightness'
 _attr_native_min_value=10
 _attr_native_max_value=100
 _attr_native_step=1
 _attr_native_unit_of_measurement='%'
 _attr_mode=NumberMode.SLIDER
 def __init__(self,entry,link):
  self.link=link;self.screen=link.screen
  self._attr_unique_id=entry.entry_id+'_brightness'
  self._attr_device_info={'identifiers':{(DOMAIN,link.config['display_id'])}}
 @property
 def available(self):return self.screen.available(self._control)
 async def async_added_to_hass(self):
  await super().async_added_to_hass();self.screen.listeners.add(self.async_write_ha_state)
 async def async_will_remove_from_hass(self):
  self.screen.listeners.discard(self.async_write_ha_state);await super().async_will_remove_from_hass()
 def _send(self,value):
  try:self.screen.command(self._control,value)
  except (ConnectionError,ValueError) as err:raise HomeAssistantError(str(err)) from err
 @property
 def native_value(self):return self.screen.states.get('brightness')
 async def async_set_native_value(self,value):self._send(value)
