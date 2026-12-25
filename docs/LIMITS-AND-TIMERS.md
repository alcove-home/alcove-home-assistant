# Limits and timer announcements

## Announce a finished timer (optional)

When a timer finishes, the display shows an alert. It doesn't make a sound, because not every display has a speaker. To hear it, add a Home Assistant automation on your own speaker. The Kitchen timer module uses a Home Assistant timer helper, and Home Assistant reports when that helper finishes:

```yaml
alias: Announce kitchen timer
triggers:
  - trigger: event
    event_type: timer.finished
    event_data:
      entity_id: timer.kitchen
actions:
  - action: tts.speak
    target:
      entity_id: tts.home_assistant_cloud
    data:
      media_player_entity_id: media_player.kitchen
      message: The kitchen timer is done.
```

Replace the three entity names with your own. Cancelling a timer doesn't trigger this.

## Limits

Each display can have:

| | Up to |
|---|---|
| Modules | 12, or 4 on the Tiles layout |
| Items in a module, such as switches, shades or timers | 4 |
| Thermostats | 4 |
| Lighting controls | 24 |
| Scenes in a Lighting module | 24 |
| Sources or favorites for a speaker | 12 |
| Readings on the Home screen | 4 |

These are the most the software accepts. Layouts near them are still being tested.
