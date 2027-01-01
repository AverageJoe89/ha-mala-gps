"""Constants for the Mala GPS integration."""

DOMAIN = "mala_gps"

# NAM system / ONI backend (same servers the official Mala app uses)
BASE_URL = "https://www.namsystem.net"
TOKEN_URL = BASE_URL + "/auth/realms/oni/protocol/openid-connect/token"
SUMMARY_URL = BASE_URL + "/rest/mala/v1.0/summary"
LOCS_URL = BASE_URL + "/rest/locs/v1.0/list"

# Keycloak confidential client extracted from the public APK (shared app secret,
# not a user secret). Sent as HTTP Basic for client authentication.
CLIENT_ID = "tick-services"
CLIENT_SECRET = "3a7847bf-0ab6-4238-a88e-e76cefdf4a7f"

USER_AGENT = "okhttp/4.12.0"

# Live telemetry (battery, charger, temperature) is only available over NAM's
# STOMP-over-SockJS event server. Flow: register a topic for the account, open a
# SockJS WebSocket, STOMP SUBSCRIBE to /topic/<topicId>, then "unpause" to make
# the server push the current device state.
EVENTS_BASE = "https://nam-events.nam.cz/oni-events-server"
EVENTS_WS = "wss://nam-events.nam.cz/oni-events-server/events"
EVENTS_REGISTER = EVENTS_BASE + "/rest/oni-events-server/v1.0/topic/register/idAccountOfOwner/{account}"
EVENTS_UNPAUSE = EVENTS_BASE + "/rest/oni-events-server/v1.0/topic/unpause/{topic}"

# Device-state field names (from the pushed telemetry message)
FIELD_BATTERY = "NCLPOWER_BATTCHARGE"
FIELD_BATTERY_DATE = "NCLPOWER_BATTCHARGE_DATE"
FIELD_BATTERY_STATE = "NCLPOWER_BATTSTATE"
FIELD_CHARGER = "NCLPOWER_CHARGER"       # "T" charging, "F" not charging
FIELD_LOW_POWER = "NCLSTATE_LOWPWR"
FIELD_TEMPERATURE = "DRIVE_TEMP"
FIELD_LAST_CONTACT = "LASTTIME"

# -- Operating mode / reporting-frequency control ---------------------------
# Switching the tracker's mode is a single POST to the commands API. The app
# sends a COMPACT body -- just the target templateId plus date/zone fields --
# and the server expands it into the full device command. Confirmed by
# capturing the official app's live POST (see probe/modes/MAP.md):
#
#   POST https://www.namsystem.net/rest/commands/v4.0/template
#   {"idObj":50744,"idTemplate":1039,"activationDate":null,
#    "expirationDate":null,"idZones":null}
#
# Notes from the capture:
#   * idObj is in the BODY, not a query string (the URL has no query).
#   * Success is HTTP 200 with an EMPTY body.
#   * The active templateId is echoed back in live telemetry as
#     NCLSTATE_LPTEMPID -- verified: it updates immediately after a switch.
#   * The mode list is fixed per device type in the app (no list endpoint);
#     these templateIds were captured for an NCL31E-1 / ANIMAL tracker.
TEMPLATE_URL = BASE_URL + "/rest/commands/v4.0/template"

# The active mode's templateId is reported back in the live telemetry.
FIELD_ACTIVE_TEMPLATE = "NCLSTATE_LPTEMPID"

MODE_POWER_OFF = "Power off"

# Geofence / "fence guarding" (templateId 1041) cannot be set from HA -- it
# needs a zone binding that isn't reverse-engineered here. But the tracker can
# be put into it from the Mala app, so it's listed as a display-only mode: the
# current-mode readout shows "Geofence" instead of "unknown", and selecting it
# from HA is rejected.
MODE_GEOFENCE = "Geofence"
TEMPLATE_GEOFENCE = 1041

# Live mode (templateId 1023) is time-limited: the server runs it temporarily
# over the device's normal mode for a fixed ~30 min window, then it reverts on
# its own. The app sends no expiry (the window is server-side), so the command
# body is identical to every other mode -- see api.async_set_mode.

# Display name -> templateId. Dropdown order follows this mapping.
MODES: dict[str, int] = {
    "Tracking mode (without trip logging)": 1039,
    "Tracking mode (trip logging)": 1021,
    "Live mode": 1023,
    "Power off": 1024,
}

# templateId -> display name, to show the tracker's current mode. Includes
# display-only modes (Geofence) that HA can read but cannot set, so the
# readout never falls back to "unknown" for a mode set from the Mala app.
MODE_BY_TEMPLATE: dict[int, str] = {tid: name for name, tid in MODES.items()}
MODE_BY_TEMPLATE[TEMPLATE_GEOFENCE] = MODE_GEOFENCE

# Every mode name HA may display (settable modes + display-only ones).
DISPLAY_MODES: list[str] = list(MODES) + [MODE_GEOFENCE]

CONF_SCAN_INTERVAL = "scan_interval"
DEFAULT_SCAN_INTERVAL = 300  # seconds

# How far back each poll looks for the newest position. The locs endpoint
# rejects ranges touching more than two calendar dates, so the client fetches
# longer windows in 24-hour chunks (see api.py).
CONF_HISTORY_HOURS = "history_hours"
DEFAULT_HISTORY_HOURS = 47
MAX_HISTORY_HOURS = 47

MANUFACTURER = "NAM system a.s."
