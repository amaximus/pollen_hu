"""Constants for the Pollen Information Hungary integration."""

import logging
from datetime import timedelta

DOMAIN = "pollen_hu"
LOGGER = logging.getLogger(__package__)

CONF_ALLDOMINANT = "all_dominant"
CONF_POLLENS = "pollens"
CONF_SSL = "ssl"
CONF_TOWN = "town"

DEFAULT_NAME = "Pollen HU"
DEFAULT_POLLENS = ["parlagfu"]
DEFAULT_TOWN = "budapest"

ATTRIBUTION = "Data provided by nngyk.gov.hu"
API_URL = "https://ugyvitel.nngyk.gov.hu/kornyezetegeszsegugy/api/pollen-search/search"
HTTP_TIMEOUT = 30
SCAN_INTERVAL = timedelta(hours=1)
# Levels measured earlier than this are not reported
MAX_AGE = timedelta(days=7)
# How long the last levels are kept when the source cannot be reached
KEEP_ON_FAILURE = timedelta(days=1)

# Towns with a monitoring station: API id -> display name
TOWNS = {
    "bekescsaba": "Békéscsaba",
    "budapest": "Budapest",
    "debrecen": "Debrecen",
    "eger": "Eger",
    "gyor": "Győr",
    "kaposvar": "Kaposvár",
    "kecskemet": "Kecskemét",
    "miskolc": "Miskolc",
    "mosonmagyarovar": "Mosonmagyaróvár",
    "nyiregyhaza": "Nyíregyháza",
    "pecs": "Pécs",
    "salgotarjan": "Salgótarján",
    "siofok": "Siófok",
    "sopron": "Sopron",
    "szeged": "Szeged",
    "szekesfehervar": "Székesfehérvár",
    "szekszard": "Szekszárd",
    "szolnok": "Szolnok",
    "szombathely": "Szombathely",
    "tatabanya": "Tatabánya",
    "veszprem": "Veszprém",
    "zalaegerszeg": "Zalaegerszeg",
}

# Pollens published by the source: key -> API id
POLLENS = {
    "alternaria": "26",
    "balvanyfa": "27",
    "ciprusfelek_tiszafafelek": "6",
    "csalanfelek": "19",
    "eger": "4",
    "epicoccum": "28",
    "fenyofelek": "18",
    "fuz": "11",
    "hars": "22",
    "juhar": "10",
    "koris": "7",
    "libatopfelek": "24",
    "lorom": "21",
    "mogyoro": "5",
    "nyar": "8",
    "nyir": "3",
    "parlagfu": "1",
    "pazsitfufelek": "2",
    "platan": "13",
    "szil": "9",
    "tolgy": "14",
    "urom": "25",
    "utifu": "20",
}

# Alternative names accepted in YAML
POLLEN_ALIASES = {
    "ciprusfelek": "ciprusfelek_tiszafafelek",
    "tiszafafelek": "ciprusfelek_tiszafafelek",
}

# Names used in the summary sensor's attributes, where they differ from the key
LEGACY_NAMES = {"ciprusfelek_tiszafafelek": "ciprusfelek/tiszafafelek"}
