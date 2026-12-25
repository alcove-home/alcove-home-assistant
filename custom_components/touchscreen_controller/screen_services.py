"""Alcove Display actions for automations: clearly named, aimed at one or more displays."""
import voluptuous as vol
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.service import async_extract_config_entry_ids
from .protocol import DOMAIN

MODES = {'light': 'Light', 'dark': 'Dark', 'night': 'Night'}
TARGET = cv.make_entity_service_schema
SERVICES = {
    'screen_off': ({}, lambda screen, data: screen.command('screen', False)),
    'screen_on': ({}, lambda screen, data: screen.command('screen', True)),
    'set_brightness': ({vol.Required('brightness'): vol.All(vol.Coerce(int), vol.Range(min=10, max=100))},
                       lambda screen, data: screen.command('brightness', data['brightness'])),
    'set_display_mode': ({vol.Required('mode'): vol.In(list(MODES))},
                         lambda screen, data: screen.command('mode', MODES[data['mode']])),
}


async def async_setup_services(hass):
    for name, (fields, apply) in SERVICES.items():
        if hass.services.has_service(DOMAIN, name):
            continue

        async def handle(call, apply=apply):
            links = hass.data.get(DOMAIN, {}).get('links', {})
            chosen = [links[e] for e in await async_extract_config_entry_ids(call) if e in links]
            if not chosen:
                raise ServiceValidationError('Choose one or more connected Alcove displays')
            failed = []
            for link in chosen:
                try:
                    apply(link.screen, call.data)
                except (ConnectionError, ValueError):
                    failed.append(link.config.get('display_id', '?'))
            if failed:
                raise HomeAssistantError('Not connected, or the firmware is too old for screen controls: ' + ', '.join(failed))

        hass.services.async_register(DOMAIN, name, handle, schema=TARGET(fields))
