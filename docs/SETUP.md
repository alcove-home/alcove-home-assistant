# Set up your Alcove display

[Home](../README.md) / Setup

## 1. Connect the display to Wi-Fi

1. Plug in the display. It shows a welcome screen the first time it starts.
2. Follow the steps on the screen, choose your Wi-Fi and enter its password. Use the same home network as Home Assistant.
3. When it says **Wi-Fi connected**, leave it on that screen.

The display uses 2.4 GHz Wi-Fi. It can't join a network that opens a sign-in web page, and guest networks often stop Home Assistant from reaching it.

## 2. Install the integration

If you don't have HACS yet, follow the [HACS setup guide](https://hacs.xyz/docs/use/) first.

1. Open **HACS** in Home Assistant.
2. Open the three-dot menu and choose **Custom repositories**.
3. Enter `https://github.com/alcove-home/alcove-home-assistant`, choose **Integration** and add it.
4. Find **Alcove Display** and download it.
5. Restart Home Assistant.

## 3. Pair your display

![Read the code on the display, enter it in Home Assistant, then approve on the display.](images/pairing.svg)

1. Go to **Settings → Devices & services**. Your display should appear as discovered; choose **Add**. If it isn't there, choose **Add integration → Alcove Display** and enter its local address.
2. Enter the five-character code shown on the display.
3. Tap **Approve** on the display. It restarts to secure the connection.
4. Give the display a name, such as Kitchen display.

A code lasts five minutes and allows five attempts. If it runs out, tap **New pairing code** on the display. You have two minutes to tap Approve.

## 4. Make it yours

Open **Display Designer** in the Home Assistant sidebar and [create your first layout](FIRST-LAYOUT.md). Only Home Assistant administrators can see it.

## Moving a display or giving it away

On the display, open its settings, then **About**, then **Reset options**.

- **Reset Home Assistant pairing** removes the connection to Home Assistant and keeps your Wi-Fi.
- **Erase this display** removes your Wi-Fi, pairing and layout, and starts the display as new. This can't be undone.

Then remove the display's entry under **Settings → Devices & services** in Home Assistant.
