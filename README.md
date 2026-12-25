<p align="center"><img src="docs/images/welcome.svg" alt="Alcove: install, pair and personalize your display" width="100%"></p>

# Alcove Display for Home Assistant

Put the controls you use every day on an Alcove display. This integration pairs the display with Home Assistant, adds the Display Designer for arranging its screen, and updates its firmware.

**[Set up a display](docs/SETUP.md)** · [Create your first layout](docs/FIRST-LAYOUT.md) · [Get help](docs/TROUBLESHOOTING.md)

> **Early release.** Alcove is new and has been used in only a few homes. Back up Home Assistant before you install or update it, and please [report problems](https://github.com/alcove-home/alcove-home-assistant/issues).

## What you need

- An Alcove display with its firmware already installed
- Home Assistant 2026.8.1 or later, with [HACS](https://hacs.xyz/docs/use/)
- 2.4 GHz Wi-Fi on the same local network as Home Assistant

## What it does

- Controls lights, climate, music, shades, switches, timers, scenes and scripts, and shows weather, tides, security and sensor readings
- Lets you design each screen in Home Assistant, without YAML
- Works over your local network. The integration and display don't use an Alcove account or cloud service
- Pairs with a code from the display's screen, and you approve the connection on the display
- Installs signed firmware updates over Wi-Fi, and goes back to the previous version if an update doesn't start properly

A few things use services you choose: the tide station search contacts NOAA, and weather, music and other modules show whatever your own Home Assistant integrations provide.

## Install

1. In Home Assistant, open **HACS**, then the three-dot menu, then **Custom repositories**.
2. Add `https://github.com/alcove-home/alcove-home-assistant` with the type **Integration**.
3. Find **Alcove Display**, download it, and restart Home Assistant.
4. [Pair your display](docs/SETUP.md#3-pair-your-display).

## Guides

| | |
|---|---|
| [Setup](docs/SETUP.md) | Wi-Fi, installing and pairing |
| [Your first layout](docs/FIRST-LAYOUT.md) | Using the Display Designer |
| [Screen controls](docs/SCREEN-CONTROLS.md) | Turning the screen off, brightness and automations |
| [Limits and timers](docs/LIMITS-AND-TIMERS.md) | How much fits, and announcing a finished timer |
| [Updates](docs/UPDATES.md) | Updating the integration and the display |
| [Troubleshooting](docs/TROUBLESHOOTING.md) | Fixing connection, pairing and layout problems |
| [Firmware source](docs/FIRMWARE.md) | Building and installing the firmware yourself |

## License

The integration and the display firmware are licensed under the [GNU General Public License v3.0](LICENSE). They include other people's work under their own licenses, listed in [NOTICE.md](NOTICE.md). The complete source for the included firmware is in this repository.

Alcove is developed independently. It isn't affiliated with or endorsed by Home Assistant, ESPHome or the Open Home Foundation.
