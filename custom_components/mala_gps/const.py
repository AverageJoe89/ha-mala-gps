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

CONF_SCAN_INTERVAL = "scan_interval"
DEFAULT_SCAN_INTERVAL = 300  # seconds

# How far back each poll looks for the newest position. The locs endpoint
# rejects ranges touching more than two calendar dates, so the client fetches
# longer windows in 24-hour chunks (see api.py).
CONF_HISTORY_HOURS = "history_hours"
DEFAULT_HISTORY_HOURS = 47
MAX_HISTORY_HOURS = 47

MANUFACTURER = "NAM system a.s."
