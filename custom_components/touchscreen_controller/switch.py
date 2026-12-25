"""Screen on or off. Off stays dark until a touch, a timer alert or Home Assistant turns it on."""
from homeassistant.exceptions import HomeAssistantError
from .protocol import DOMAIN
from homeassistant.components.switch import SwitchEntity
PARALLEL_UPDATES=0

async def async_setup_entry(hass,entry,async_add_entities):
 async_add_entities([AlcoveScreen(entry,hass.data[DOMAIN]['links'][entry.entry_id])])

class AlcoveScreen(SwitchEntity):
 _attr_has_entity_name=True
 _attr_should_poll=False
 _attr_name='Screen'
 _attr_icon='mdi:monitor'
 _control='screen'

 def __init__(self,entry,link):
  self.link=link;self.screen=link.screen
  self._attr_unique_id=entry.entry_id+'_screen'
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
 def is_on(self):return self.screen.states.get('screen')
 async def async_turn_on(self,**kwargs):self._send(True)
 async def async_turn_off(self,**kwargs):self._send(False)
