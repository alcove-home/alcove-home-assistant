# Firmware source

[Home](../README.md) / Firmware source

You don't need this page to use a display. It's for anyone who wants to read, change or rebuild the firmware.

This repository holds the complete source for the firmware in `custom_components/touchscreen_controller/firmware`: **0.9.19, build 2026122501**. Each release's tag matches the firmware it contains. ESPHome downloads the other components, at the versions in [NOTICE.md](../NOTICE.md).

| Folder | Contents |
|---|---|
| `firmware/` | Screens, controls and shared behavior, and the fonts |
| `provisioning/` | On-device setup, pairing, recovery and wireless updates |
| `square/`, `portrait/` | Settings for each board, and the build scripts |
| `tools/` | The release signing tool |

## Boards

| Model | Board | File |
|---|---|---|
| Square | Guition 4848S040 (ESP32-S3) | `square/alcove-square.yaml` |
| Square | Waveshare ESP32-S3-Touch-LCD-4 Rev4.0 | `square/alcove-square-ws4.yaml` |
| Portrait | Guition JC4880P443, ESP32-P4 older than v3 | `portrait/alcove-portrait.yaml` |
| Portrait | ESP32-P4 v3.1 or later | `portrait/alcove-portrait-v3.yaml` |

Firmware for the wrong board leaves a black screen.

## Build

Use Python 3.12 or later.

```bash
python3 -m venv .venv
.venv/bin/pip install esphome==2026.9.0
export ALCOVE_FW_VERSION=0.9.19 ALCOVE_FW_BUILD=2026122501
.venv/bin/python square/build_square.py
.venv/bin/python portrait/build_portrait.py
.venv/bin/esphome compile square/alcove-square-ws4.yaml
```

The two scripts write the configurations listed above, and ESPHome compiles them. A build includes the time it was made, so its bytes differ from the released file.

## Install your own build

You can install changed firmware on a display you own. Nothing locks the hardware to Alcove's firmware. Connect the display with a USB-C data cable and run:

```bash
.venv/bin/esphome upload square/alcove-square-ws4.yaml --device /dev/YOUR_PORT
```

Wireless updates from Home Assistant accept only firmware signed with Alcove's release key. To use that route for your own builds, create a key with `tools/firmware_release.py`, put its public half in `provisioning/components/alcove_firmware/trust_key.h`, and install that build once over USB.

Back up the display first. Alcove can't help recover a display running changed firmware, but installing the released firmware again over USB is always possible.
