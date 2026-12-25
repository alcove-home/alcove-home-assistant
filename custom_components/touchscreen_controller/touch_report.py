"""Tells Home Assistant when a Waveshare display started without working touch.

The firmware checks the touch chip at start-up (square/waveshare_touch.h) and reports
"Touch problem" until a touch shows it works again. The display can only fix this by
being unplugged, so the owner gets a repair notice saying so, not just a sensor.
"""
from .protocol import DOMAIN

ISSUE = 'touch_not_responding'
WAVESHARE = 'kitchen_s3_ws4'


def watch(hass, entry, screen, registry):
    """Raise the repair notice while the display reports the problem; clear it once it doesn't."""
    issue = f'{ISSUE}_{entry.entry_id}'

    def update():
        state = screen.states.get('touch')
        if state is True:
            registry.async_create_issue(hass, DOMAIN, issue, is_fixable=False, severity=registry.IssueSeverity.WARNING,
                                        translation_key=ISSUE, translation_placeholders={'name': entry.title})
        elif state is False:
            registry.async_delete_issue(hass, DOMAIN, issue)
        # No state (disconnected, or firmware without the report): leave any notice as it is.

    screen.listeners.add(update)
    update()

    def stop():
        screen.listeners.discard(update)
        registry.async_delete_issue(hass, DOMAIN, issue)
    return stop
