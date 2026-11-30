# Bluetooth bridge

A small ESP32 board next to the LED panel, flashed with [ESPHome](https://esphome.io) as a
Bluetooth proxy. actionLED connects to it over Wi-Fi (ESPHome native API, port 6053) and talks to
the panel through it. The server then needs no Bluetooth adapter, and the panel gets a strong
signal instead of one from across the house.

Made for an **M5Stack Atom Lite** (original ESP32, the board ESPHome's Bluetooth proxy is most
mature on). Any ESP32 with Bluetooth LE should do: change `board:` in
[`actionled-bridge.yaml`](actionled-bridge.yaml).

## Flash it (once, over USB)

```sh
python -m venv ~/.esphome-venv
~/.esphome-venv/bin/pip install esphome          # Scripts\pip on Windows
~/.esphome-venv/bin/esphome run bridge/actionled-bridge.yaml --device /dev/ttyUSB0   # or COM3
```

On Windows run it from PowerShell or cmd (ESPHome refuses Git Bash), and either enable long paths
or set `ESPHOME_ESP_IDF_PREFIX` to a short folder such as `C:\esp-idf`.

## Give it the Wi-Fi network

The configuration has no Wi-Fi password in it. With the board still on USB:

```sh
~/.esphome-venv/bin/python bridge/improv_wifi.py /dev/ttyUSB0   # or COM3
```

It lists the networks the board sees, asks for the name and the password (not echoed, not saved
on the computer), and prints the address the board got. Give that address a fixed DHCP lease in
your router.

## Use it

1. Plug the board into any USB charger near the panel.
2. In actionLED's web page: Settings → Panel → Bluetooth bridge = the board's IP address, Save.
   The status chip then reads "Panel connected (bridge 192.168.1.x)".

Later updates can go over Wi-Fi: `esphome run bridge/actionled-bridge.yaml --device <ip>`.

**Do not add the board to Home Assistant**, even if it shows up there: an ESPHome Bluetooth proxy
serves one API client at a time, and Home Assistant would take it from actionLED. mDNS is off in
this configuration so that Home Assistant does not discover it.

The API has no encryption key and OTA has no password, so anyone on your LAN could use or reflash
the board, as they can use actionLED's web page. actionLED does not support an API key yet.
