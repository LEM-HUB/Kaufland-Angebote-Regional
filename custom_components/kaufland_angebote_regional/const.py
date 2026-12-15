"""Constants for the Kaufland-Angebote-Regional integration."""

from __future__ import annotations

DOMAIN = "kaufland_angebote_regional"
PLATFORMS = ["button", "sensor"]

# Configuration keys
CONF_REGION_CODE = "region_code"
CONF_STORE_NUMBER = "store_number"
CONF_PRODUCT_FILTERS = "product_filters"
CONF_UPDATE_INTERVAL = "update_interval"

# Defaults and limits
DEFAULT_UPDATE_INTERVAL = 12  # hours
MIN_UPDATE_INTERVAL = 1  # hours
MAX_UPDATE_INTERVAL = 24  # hours

# Public Kaufland endpoints
LEAFLET_VIEW_URL = (
    "https://leaflets.kaufland.com/de-DE/{identifier}/view/flyer/page/1"
)
FLYER_API_URL = "https://endpoints.leaflets.schwarz/v4/flyer"
STORE_PAGE_URL = (
    "https://filiale.kaufland.de/service/filiale.storeName=DE{store_number}.html"
)
OFFERS_OVERVIEW_URL = "https://filiale.kaufland.de/angebote/uebersicht.html"

ATTRIBUTION = "Daten von Kaufland (leaflets.kaufland.com / filiale.kaufland.de, inoffiziell)"

# Sensor attributes (compatible with the ha-aldi / discounts-card shape)
ATTR_DISCOUNTS = "discounts"
ATTR_PRODUCT = "product"
ATTR_PRICE = "price"
ATTR_BASE_PRICE = "base_price"
ATTR_PICTURE = "picture_link"
ATTR_CATEGORY = "category"
ATTR_BRAND = "brand"
ATTR_VALID_UNTIL = "valid_until"
ATTR_LEAFLET_URL = "leaflet_url"
ATTR_CALENDAR_WEEK = "calendar_week"

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:133.0) Gecko/20100101 Firefox/133.0",
]
