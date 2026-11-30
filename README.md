# Mala GPS — Home Assistant integration

Unofficial Home Assistant integration for **Mala GPS** trackers (made by NAM
system a.s., Czechia). It signs in to NAM's ONI cloud with your Mala account and
exposes each tracker as a `device_tracker` on the map, plus speed and last-fix
sensors.

> ⚠️ **Unofficial.** It uses the same private cloud API as the Mala mobile app.
> There is no public/supported API, so NAM could change or block it at any time.
> Use at your own risk, and prefer a dedicated **family-sharing sub-account** for
> Home Assistant rather than your main login.

## What you get

For every tracker on the account:
- **Device tracker** — latitude/longitude on the HA map, with `speed` and
  `last_fix` attributes.
- **Speed** sensor (km/h, assumed — see notes).
- **Last fix** sensor (timestamp of the most recent position).

## Logo

The integration ships its own logo in `custom_components/mala_gps/brand/`
(`icon.png`, `logo.png` and `@2x` variants). Home Assistant 2026.3 and newer
shows it automatically; older versions show a placeholder. The Mala logo is a
trademark of NAM system a.s.

## Install (HACS, recommended)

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

- **Battery level is not available over REST.** The device's live telemetry
  (`NCLPOWER_BATTCHARGE`, `NCLPOWER_BATTSTATE`, …) is pushed only over a
  STOMP-over-SockJS WebSocket (`nam-events.nam.cz/oni-events-server`). No REST
  endpoint returns a battery snapshot (`/mala/.../unit` 404s; command history
  only holds stale config). Adding battery therefore requires a persistent
  STOMP/SockJS client in the integration — a separate, larger piece of work that
  also needs the live subscription handshake to be captured from the app.
- The **speed** unit is assumed to be km/h; adjust if NAM's values suggest
  otherwise.
- The position endpoint rejects ranges spanning more than two calendar dates;
  the integration queries the configured window in 24-hour pieces (newest
  first) and uses the newest point it finds.

## How it works (for maintainers)

- Auth: OpenID Connect password grant at
  `https://www.namsystem.net/auth/realms/oni/protocol/openid-connect/token`
  (Keycloak realm `oni`), client `tick-services` via HTTP Basic.
- Devices: `GET /rest/mala/v1.0/summary` → `assets[].idObj`.
- Positions: `GET /rest/locs/v1.0/list?id=<idObj>&timefrom=<ISO-Z>&timeto=<ISO-Z>`
  → `{ "<idObj>": { "<timestamp>": { "la": lat, "lo": lon, "sp": speed, "dt": time } } }`.

All credentials/secrets here come from the public Android app.
