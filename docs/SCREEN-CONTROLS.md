# Screen controls in automations

Each display has three controls in Home Assistant, on the display's device page:

| Control | What it does |
|---|---|
| Screen (switch) | Off turns the screen dark. A touch, a finished timer or turning it back on wakes it. |
| Brightness (number, 10–100%) | The same setting as the Brightness slider in the display's Settings. |
| Display mode (select: Light, Dark, Night) | The same choice as Appearance in the display's Settings. Night uses 20% brightness and goes back to your earlier brightness when you leave it. |

In an automation, the clearest way is the Alcove Display actions: **Turn screen off**, **Turn screen on**, **Set screen brightness** and **Set display mode**. In Add action, search for "Alcove" or pick the display, and choose the display or displays as the target. The generic entries listed under the display, such as "Set number value" or "Select next option", change the same three controls but don't say which.

These need display firmware with screen controls. On older firmware the three controls show as unavailable until you update it.

Some things to know:
- A dark screen still answers touch. The first tap only wakes it, so it can't press anything by accident.
- The display still dims when idle and follows its night hours. Brightness sets the level it uses when someone is using it.
- None of the three is kept after the display restarts. It comes back on, at its usual brightness and with the mode from your layout.
- Saving a layout in the Display Designer sets Display mode back to the layout's mode.

## Example: screen off at bedtime, on in the morning

```yaml
alias: Bedside screen
triggers:
  - trigger: time
    at: "22:30:00"
    id: night
  - trigger: time
    at: "07:00:00"
    id: morning
actions:
  - choose:
      - conditions:
          - condition: trigger
            id: night
        sequence:
          - action: touchscreen_controller.screen_off
            target:
              device_id: YOUR_DISPLAY_DEVICE_ID
      - conditions:
          - condition: trigger
            id: morning
        sequence:
          - action: touchscreen_controller.screen_on
            target:
              device_id: YOUR_DISPLAY_DEVICE_ID
          - action: touchscreen_controller.set_display_mode
            target:
              device_id: YOUR_DISPLAY_DEVICE_ID
            data:
              mode: light
          - action: touchscreen_controller.set_brightness
            target:
              device_id: YOUR_DISPLAY_DEVICE_ID
            data:
              brightness: 80
```

Built in the automation editor, the display is picked from a list and the device ID is filled in for you.
