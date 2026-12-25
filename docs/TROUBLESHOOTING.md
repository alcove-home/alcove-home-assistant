# Troubleshooting

[Home](../README.md) / Troubleshooting

You rarely need to erase a display. Try the steps here first.

## The display isn't discovered

- Check that the display is on the same network as Home Assistant, not a guest network.
- Choose **Settings → Devices & services → Add integration → Alcove Display** and enter the display's local address, which you can find in your router's device list.
- Automatic discovery often doesn't cross separate networks or VLANs, or reach Home Assistant in a Docker bridge network. Entering the address still works if Home Assistant can reach TCP port 6053 on the display.

Never open a port to the internet for this.

## Pairing doesn't finish

- Use the code that's on the display now. Tap **New pairing code** for a fresh one.
- Tap **Approve** on the display within two minutes.
- If the display was reset, Home Assistant asks you to pair it again and keeps its layout.

## A control doesn't respond

Check that the device works in Home Assistant, then check in the Designer that the control uses the right one. Wait for the display to reconnect if its connection was interrupted.

## A layout hasn't appeared

Check which display is selected in the Designer, and that it's connected. If the display's firmware is too old for a setting, the Designer says so. [Update the firmware](UPDATES.md#display-firmware).

## Touch doesn't respond

Unplug the display for 10 seconds, then plug it back in. Restarting without removing power may not be enough.

## The display shows a recovery screen

It opens recovery after several starts that didn't finish, including quickly unplugging and plugging it in several times. Your Wi-Fi and pairing are safe.

- **Restore last working layout** goes back to the layout that last worked.
- **Start with a clean display** ignores the saved layout until you save a new one from the Designer.

## Get help

[Open an issue](https://github.com/alcove-home/alcove-home-assistant/issues) with your display model, the integration and firmware versions, your Home Assistant version and what you saw.

Issues are public. Leave out Wi-Fi passwords, pairing codes, encryption keys, access tokens, addresses and full configuration files. Report security problems [privately](../SECURITY.md).
