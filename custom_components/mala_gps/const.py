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

CONF_SCAN_INTERVAL = "scan_interval"
DEFAULT_SCAN_INTERVAL = 300  # seconds

# How far back each poll looks for the newest position. The locs endpoint
# rejects ranges touching more than two calendar dates, so the client fetches
# longer windows in 24-hour chunks (see api.py).
CONF_HISTORY_HOURS = "history_hours"
DEFAULT_HISTORY_HOURS = 47
MAX_HISTORY_HOURS = 47

MANUFACTURER = "NAM system a.s."
