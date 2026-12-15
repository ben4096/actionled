<img src="docs/icon.png" width="96" align="right" alt="">

# actionLED

Turn a cheap Bluetooth LED panel into a home information display.

actionLED drives **BK Light ACT1025** panels (64×16 pixels, advertised as `LED_BLE_xxxxxxxx`,
sold with the "LED" phone app) and should work with other panels of the same iPixel family. It runs
as a small Docker container (made for Unraid) and shows, in turn:

- a clock, the date and the weather (Open-Meteo, no API key);
- your own text pages;
- **Home Assistant** pages: any Jinja template, updated live (`{{ states('sensor.living_room_temperature') }}°C`);
- **alerts** that cut in: from Home Assistant automations, from the web page, or from any script
  through the HTTP API;
- **films** for the season: Christmas, New Year with a countdown that ends exactly at midnight, the first day of
  spring, summer, autumn and winter, and birthdays, as a page of their own or behind a message;
- effects for any page or alert: falling snow and a red-and-green Christmas mode (drawn by
  actionLED), and the panel's own blink, breathe, laser;
- a **night mode**: dimmed from sunset (or a set time), screen off at night, back on in the morning.

Everything is drawn on the server (fonts, 12×12 icons, colours) and sent to the panel as a PNG, or as
an animated GIF that the panel plays itself when the text is too long to fit.

![web page](docs/screenshot.jpg)

![the Christmas films](docs/christmas.gif)

## Requirements

One way to reach the panel over Bluetooth:

- **A Bluetooth bridge** (recommended): a small ESP32 board flashed as an ESPHome Bluetooth proxy,
  plugged in near the panel. actionLED talks to it over Wi-Fi, so the server needs no Bluetooth
  and the signal is strong. See [`bridge/`](bridge/README.md). Set its address in the web page
  (Settings → Panel → Bluetooth bridge) or with `ACTIONLED_BRIDGE`.
- **Or a Bluetooth LE adapter on the Docker host.** On Unraid it must not be passed through to a VM.
  The stock Unraid kernel has the drivers and Realtek firmware (RTL8761B dongles work).
  This needs host networking: Linux Bluetooth sockets only exist in the host network namespace.
  The container runs its own BlueZ and D-Bus, so the host needs nothing else.

## Install on Unraid

1. Copy [`unraid/my-actionled.xml`](unraid/my-actionled.xml) to
   `/boot/config/plugins/dockerMan/templates-user/` on the server.
2. Docker tab → Add container → pick the `actionled` template, fill in Home Assistant if you want it,
   and apply.
3. Open `http://<server>:8770/`.

Or with plain Docker:

```sh
docker run -d --name actionled --network host --cap-add NET_ADMIN --cap-add NET_RAW \
  -v /mnt/user/appdata/actionled:/config -e TZ=Europe/Paris \
  -e HA_URL=http://homeassistant.local:8123 -e HA_TOKEN=... \
  ghcr.io/ben4096/actionled:latest
```

## Home Assistant

Create a long-lived access token for actionLED (HA → your profile → Security) and set `HA_URL` and
`HA_TOKEN` on the container. They are deliberately not editable from the web page, which has no login.
If HA refuses the token, actionLED stops trying until the container restarts, so it never gets its
address banned.

**Alerts**: fire the event `actionled_notify` from any automation or script:

```yaml
- event: actionled_notify
  event_data:
    text: "Washing machine done!"
    icon: bell          # optional
    color: "00ff80"     # optional
    seconds: 20         # optional
    effect: snow        # optional; a film name works too (santa, lights…), even without a text
```

**Sensor pages**: add a "Home Assistant" page in the web interface with a template. If the template
renders nothing, the page is skipped, which makes conditional pages easy:
`{% if is_state('binary_sensor.front_door', 'on') %}Door open{% endif %}`.

## HTTP API

| Method | Path | Body |
|---|---|---|
| GET | `/api/status` | |
| GET | `/api/preview` | what the panel shows now (PNG or GIF) |
| POST | `/api/notify` | `{"text": "...", "color": "00ff80", "icon": "bell", "seconds": 15}` |
| GET | `/api/scenes` | the films, their theme and whether it is in season |
| POST | `/api/image?seconds=30` | an image file, `Content-Type: image/*` |
| GET, POST | `/api/pages` | page list / new page |
| PUT, DELETE | `/api/pages/{id}` | |
| POST | `/api/pages/order` | `{"ids": [...]}` |
| GET, PUT | `/api/settings` | |
| POST | `/api/pause`, `/api/resume` | `{"minutes": 10}`: free the Bluetooth link for the phone app |

A notification that arrives while the screen is off is dropped, unless it has `"keep": true`: then it is
shown when the screen comes back on (if it is less than 12 hours old). Use it for news that still matters
in the morning, not for "will be home soon".

POST bodies must be `application/json` (or `image/*`), which makes browsers send a CORS preflight that
the server never answers: other web sites cannot drive the panel.

Icons: `alarm`, `alert`, `backpack`, `bell`, `chart`, `check`, `cloud`, `dishwasher`, `door`, `fog`,
`gift`, `graduation`, `heart`, `home`, `info`, `memo`, `no_entry`, `partly_cloudy`, `printer`, `rain`,
`school`, `snow`, `storm`, `sun`, `thermometer`, `tree`, `washer`. Characters the font
cannot draw (most emoji) are left out.

Effects (`"effect"` in `/api/notify`, or per page): `scroll` (default: only when the text is too long),
`snow` (text over falling snow), `christmas` (the same, letters alternately red and green), and the
panel's own `blink`, `breathe`, `laser`, `fixed`, `scroll_right`. Those show one screen only, so a
text too long for the screen scrolls instead. Use pure colours (`ff0000`, not
`ff4040`): on these LEDs a red with some green and blue in it looks pink.

### Films

| When | Films |
|---|---|
| 1 to 30 December | `santa`, `express`, `living-room`, `magic`, `baubles`, `lights`, `snowball`, `northern`, `present` |
| 31 December | `paris`, `champagne`, `sparkler`; at 23:59:50, `midnight-<year>` |
| 1 January | `jackpot-<year>` and the three above |
| 1 March, St David's Day | `daffodils`, `dragon`, `valley` |
| 31 October | `manor`, `pumpkins`, `eyes`, `potion`, `skeletons` |
| First day of each season | `spring`, `summer`, `autumn`, `winter` (the dates are computed) |
| Birthdays | `<name>-party`, `<name>-cake-<age>`, `<name>-balloons-<age>` |

![New Year](docs/newyear.gif)
![The first day of each season](docs/seasons.gif)
![St David's Day](docs/stdavid.gif)
![Halloween](docs/halloween.gif)

A film always plays whole, twice, before the panel moves on. Three ways to use them:

- an "Animation" page in the carousel, with one film or `surprise`: the films of the current season in turn,
  every 10 minutes by default. On feast days (24, 25, 26 and 31 December,
  1 January, 1 March, 31 October, birthdays, family days) there is one in every round, and the films of the day come back one time in two. Out of season, the page is skipped;
- `{"effect": "santa"}` as an alert: the film alone (`"season"`: the star film of the season, whatever it is);
- the same with a `text`: a few seconds of the film, dimmed, behind the text, which is shown a few words at a
  time when it is too wide (a very long one falls back to plain scrolling).

They are 12 to 19 s long, at 20 frames per second, and take 12 to 22 s to send (about 15 KB/s); the panel
accepted files up to 356 KB, and refused 714 KB. Messages and alerts come first: one that arrives
during an upload stops it, shows about a second later, and the film is sent again afterwards. They are computed in advance by [`films/`](films/), a small
renderer working in linear light with bloom: `python films/make.py` writes them to `actionled/films/<theme>/`
(it needs numpy and, for one title, a Windows font; the container needs neither). To add a season, add its
films there and its dates to `THEMES` in [`actionled/scenes.py`](actionled/scenes.py).

**New Year's Eve.** The screen stays on until 00:30 (a setting). The panel plays a film once it has all of it: the
countdown is sent early, its last part is held back, and zero falls on midnight within half a second or so.
The films that show the year exist up to 2030 (`YEARS` in `films/make.py`). After that the countdown ends on
HAPPY NEW YEAR, without the year, and `jackpot` is left out.

**Birthdays.** Names and dates stay out of the image and of this repository. Write `birthdays.json`:

```json
[{"name": "Alex", "date": "2015-05-04", "color": "2090ff"}]
```

then `python films/birthday.py birthdays.json films 20` renders the films of the next twenty birthdays. After that only
`<name>-party`, which has no age, is left. Put both
the json and the `films` folder in the data folder (`/config`), and restart.

**Family days.** For a wedding anniversary, or any other private day, put your own 64x16 GIFs in `films/family/` in the data
folder, each `<name>.gif` with a `<name>.screen.gif` for the web page (the same picture will do), and write `family.json` beside `birthdays.json`:

```json
[{"date": "08-14", "since": 2001, "films": ["years-{years}", "rings", "waltz"]}]
```

They play every year on that day. With `since` (optional), `{years}` is the number of years: `years-26` in 2027. If it is also a birthday, the films of both take turns.

## The protocol

Reverse-engineered, checked on a real ACT1025:

- GATT service `00fa`: write to `fa02`, replies are notifications on `fa03`.
- Opening: `08 00 01 80 HH MM SS 00` (sets the clock; the reply's byte 4 is the device type,
  `0x83` = 64×16), then `04 00 05 80`.
- File frame: `len(2, LE) kind 00 option size(4, LE) crc32(4, LE) tail data`, in 12 KB windows
  (option `00` for the first, `02` after).
  PNG: kind `02`, tail `00 65`, final ack `05 00 02 00 03`.
  GIF: kind `03`, tail `02 65`, final ack `05 00 03 00 03`.
- Native text (the panel scrolls it itself): `05 00 12 80 07`, `07 00 08 80 01 00 03`, then a frame
  with header `00 01 00` and tail `00 65` around an iPixel text record: `n 00 01 01 effect speed 00`,
  a colour, `00 00 00 00`, then per glyph `00` + colour + 16 row bytes (8×16, bit 0 = left). Ack
  `05 00 00 01 03`. actionLED draws the whole line with a proportional font and cuts it into 8-pixel
  tiles, so the scrolling text looks like the still frames. (Bk-Light-AppBypass sends the same bytes
  but reads the glyphs as 8×10 padded with three empty rows, which puts the text high.)
- Brightness `05 00 04 80 LL` (0-100), screen `05 00 07 01 00|01`.
- Frame acks look like `05 00 KK 00 SS`; command replies like `05 00 CC 80 SS` (brightness:
  `05 00 04 80 01`). Telling them apart matters: a late command reply is not a frame ack.
- The panel acknowledges some frames it does not display (iPixel-style text frames), so only an ack
  *and* a look at the panel prove a command works.
- Writes without response are about 4× faster than acknowledged writes, but some get lost when many are on
  their way. actionLED has one write in six acknowledged, in chunks as big as the MTU allows. The CRC plus the final ack
  still catch a corrupted upload.

Credits: [Bk-Light-AppBypass](https://github.com/Pupariaa/Bk-Light-AppBypass) and
[pypixelcolor](https://github.com/lucagoc/pypixelcolor), whose work made this one quick.

## Development

```sh
pip install -r requirements-dev.txt
python -m pytest tests/
python -m actionled serve        # data in ~/.actionled, web page on :8770
```

## Licence

MIT
