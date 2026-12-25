"""Display mode: Light, Dark or Night, the same choice as Appearance in the display Settings."""
from homeassistant.exceptions import HomeAssistantError
from .protocol import DOMAIN
from homeassistant.components.select import SelectEntity
PARALLEL_UPDATES=0

async def async_setup_entry(hass,entry,async_add_entities):
 async_add_entities([AlcoveDisplayMode(entry,hass.data[DOMAIN]['links'][entry.entry_id])])

class AlcoveDisplayMode(SelectEntity):
 _attr_has_entity_name=True
 _attr_should_poll=False
 _attr_name='Display mode'
 _attr_icon='mdi:theme-light-dark'
 _control='mode'

 def __init__(self,entry,link):
  self.link=link;self.screen=link.screen
  self._attr_unique_id=entry.entry_id+'_mode'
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
 def options(self):return self.screen.options()
 @property
 def current_option(self):
  value=self.screen.states.get('mode');return value if value in self.options else None
 async def async_select_option(self,option):self._send(option)
