"""Constants for the HiOrg Calendar integration."""

DOMAIN = "hiorg_calendar"

# Configuration
CONF_URL = "url"
CONF_SCAN_INTERVAL = "scan_interval"

# Defaults
DEFAULT_SCAN_INTERVAL = 300  # 5 minutes in seconds
DEFAULT_NAME = "HiOrg Calendar"

# Scan interval limits
MIN_SCAN_INTERVAL = 60  # 1 minute in seconds
MAX_SCAN_INTERVAL = 86400  # 24 hours in seconds

# Event types
EVENT_TYPE_TERMIN = "termin"
EVENT_TYPE_DIENST = "dienst"

# Material (room) reservation feed
CONF_MATERIAL_URL = "material_url"
CONF_ROOMS = "rooms"
CONF_PREHEAT_MINUTES = "preheat_minutes"

DEFAULT_ROOMS = "Lehrsaal EG, Jugendraum OG, Büro OG"
DEFAULT_PREHEAT_MINUTES = 120
MAX_PREHEAT_MINUTES = 1440
