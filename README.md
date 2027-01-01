# Mala GPS — Home Assistant integration

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz/docs/faq/custom_repositories)
[![GitHub release](https://img.shields.io/github/v/release/AverageJoe89/ha-mala-gps?display_name=tag)](https://github.com/AverageJoe89/ha-mala-gps/releases)
[![Validate](https://github.com/AverageJoe89/ha-mala-gps/actions/workflows/validate.yml/badge.svg)](https://github.com/AverageJoe89/ha-mala-gps/actions/workflows/validate.yml)
[![License: MIT](https://img.shields.io/github/license/AverageJoe89/ha-mala-gps)](LICENSE)

Unofficial Home Assistant integration for **Mala GPS** trackers (made by NAM
system a.s., Czechia). It signs in to NAM's ONI cloud with your Mala account and
exposes each tracker as a `device_tracker` on the map, plus battery, speed and
other sensors.

**Requires Home Assistant 2024.11 or newer.**

[![Open your Home Assistant instance and open this repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=AverageJoe89&repository=ha-mala-gps&category=integration)

> ⚠️ **Unofficial.** It uses the same private cloud API as the Mala mobile app.
> There is no public/supported API, so NAM could change or block it at any time.

## What you get

For every tracker on the account:

| Entity | Type | Unit / values | Notes |
|---|---|---|---|
| Location | `device_tracker` | lat/lon on the map | exposes `speed` and `last_fix` attributes |
| Speed | sensor | km/h *(assumed)* | see [Notes](#notes--limitations) |
| Last fix | sensor | timestamp | time of the most recent position |
| Battery | sensor | % | |
| Battery state | sensor | HIGH / MEDIUM / LOW | |
| Temperature | sensor | °C | |
| Last contact | sensor | timestamp | last time the tracker reached the server |
| Charging | `binary_sensor` | on / off | on while the tracker is on its charger |
| Low power | `binary_sensor` | on / off | power-saving **mode**, not a low-charge warning — use **Battery %** for that |
| Mode | `select` | operating mode | change how often the tracker reports — see below |

## Changing the tracker mode

The **Mode** select changes the tracker's operating mode — effectively how often
it reports its position — the same presets the Mala app offers:

- **Tracking mode (without trip logging)** — periodic, battery-saving (default).
- **Tracking mode (trip logging)** — reports more often while moving, logs trips.
- **Live mode** — ~5-second updates for a short window; heavy on battery.
- **Power off** — ⚠️ **switches the tracker off completely.** It can only be turned
  back on by physically placing it on its recharging mat; no command can wake it
  remotely. Select this only if you really mean to.

The **Mode** select keeps showing the mode you picked, even while the change is
still being applied. A change takes effect on the tracker's **next check-in** —
usually within a few seconds, but it can queue for a while when the tracker is
idle. While your pick hasn't taken effect yet, the select exposes `pending: true`
(plus `pending_mode` and `active_mode` attributes).

A separate **Active mode** sensor (diagnostic) always shows the mode the tracker
is *actually* in, so you can see both your selection and the live state side by
side. Mode names and availability depend on the tracker type (these match an
animal tracker).

**Geofence / "fence guarding"** can't be set from Home Assistant — it needs a
zone binding that isn't supported here, so set it in the Mala app. It is
**display-only**: while the tracker is in Geofence, the **Active mode** sensor
reads `Geofence`, while the **Mode** select shows no value (Geofence isn't a
settable option). Pick any mode in the select to switch the tracker out of it.

> **Tip — show a greyed "(Pending)" label.** The select's state can only be a
> real mode name, so the "(Pending)" marker lives in an attribute. A Markdown
> card can render it (adjust the entity id to your tracker):
>
> ```yaml
> type: markdown
> content: >
>   **Mode:** {{ states('select.dotka_mode') }}{% if
>   state_attr('select.dotka_mode', 'pending') %}
>   <font color="grey">(Pending)</font>{% endif %}
> ```

## Logo

The integration ships its own logo in `custom_components/mala_gps/brand/`
(`icon.png`, `logo.png` and `@2x` variants). Home Assistant 2026.3 and newer
shows it automatically; older versions show a placeholder. The Mala logo is a
trademark of NAM system a.s.

## Install (HACS, recommended)

Click the badge at the top ("Open this repository inside HACS") to add it in one
step, then install **Mala GPS** — or do it manually:

1. HACS → ⋮ → *Custom repositories* → add this repo, category **Integration**.
2. Install **Mala GPS**, then restart Home Assistant.
3. *Settings → Devices & Services → Add Integration → Mala GPS*.
4. Enter your Mala account e-mail and password.

## Install (manual)

Copy `custom_components/mala_gps/` into your HA `config/custom_components/`
folder and restart.

## Options

*Settings → Devices & Services → Mala GPS → Configure* lets you change:
- **Polling interval**: default 300 s, range 60–3600 s.
- **Position history window**: how far back each poll looks for the newest
  position. Default 47 hours (the maximum), range 1–47 hours. The server
  rejects any single request whose range touches more than two calendar
  dates, so windows over 24 hours are fetched in 24-hour pieces, newest first. If the tracker reports less often than the window, the last known
  position is kept. When there is no known position yet (e.g. right after an
  HA restart), the integration looks back the full 47 hours once to fill it in.

Options require Home Assistant 2024.11 or newer.

## How often does it update?

Home Assistant can only show positions as often as the **tracker itself reports**
them. That is set by the tracker's profile in the Mala app:
- Battery-saving / periodic modes report roughly once per hour (or less).
- Live mode reports every few seconds but drains the battery in hours.

Polling faster than the tracker reports will not produce fresher positions.

## Notes / limitations

- **Battery/charging/temperature** come from the device's live telemetry, which
  is pushed only over a STOMP-over-SockJS WebSocket
  (`nam-events.nam.cz/oni-events-server`), not any REST endpoint. Each poll the
  integration registers an event topic, opens the socket, subscribes and
  "unpauses" it to receive one state snapshot. These values update when the
  tracker reports (promptly on a charge-state change; otherwise on its periodic
  schedule), so they can lag the battery's true level between reports.
- The **speed** unit is assumed to be km/h; adjust if NAM's values suggest
  otherwise.
- The position endpoint rejects ranges spanning more than two calendar dates;
  the integration queries the configured window in 24-hour pieces (newest
  first) and uses the newest point it finds.

## Troubleshooting

- **Battery, temperature or charging show *unavailable* or look stale.** These
  come from the tracker's live telemetry socket and are fetched best-effort on
  each poll. They only change when the tracker itself reports — promptly after a
  charge-state change, otherwise on its periodic schedule — so they can lag
  reality and may be briefly missing right after a restart.
- **The position doesn't move, or updates slowly.** Home Assistant can only be
  as fresh as the tracker reports. The rate is set by the tracker's profile in
  the Mala app (battery-saving modes report roughly hourly), not by the polling
  interval, so polling faster will not help.
- **Login fails (`Invalid e-mail or password`).** Use the exact e-mail and
  password from the Mala app. If you'd rather not store your main login, create a
  **family-sharing sub-account** in the Mala app and use that here.
- **No devices appear after setup.** Make sure the account actually has a tracker
  shared with it in the Mala app; the integration only sees trackers that account
  can view.

## How it works (for maintainers)

- Auth: OpenID Connect password grant at
  `https://www.namsystem.net/auth/realms/oni/protocol/openid-connect/token`
  (Keycloak realm `oni`), client `tick-services` via HTTP Basic.
- Devices: `GET /rest/mala/v1.0/summary` → `assets[].idObj`.
- Positions: `GET /rest/locs/v1.0/list?id=<idObj>&timefrom=<ISO-Z>&timeto=<ISO-Z>`
  → `{ "<idObj>": { "<timestamp>": { "la": lat, "lo": lon, "sp": speed, "dt": time } } }`.
- Live telemetry (battery/charger/temperature) on `nam-events.nam.cz/oni-events-server`:
  `POST /rest/oni-events-server/v1.0/topic/register/idAccountOfOwner/<pkUser>` → `{topicId}`;
  SockJS WebSocket at `/events/<server>/<session>/websocket`; STOMP `SUBSCRIBE /topic/<topicId>`;
  `POST /rest/oni-events-server/v1.0/topic/unpause/<topicId>`; the pushed message is
  `{ "<idObj>": [ { "name": "NCLPOWER_BATTCHARGE", "value": 90 }, … ] }`.

All credentials/secrets here come from the public Android app.
