"""Sensor platform for the Kaufland-Angebote-Regional integration."""

from __future__ import annotations

import hashlib
import logging
import re
from typing import Any

from homeassistant import config_entries
from homeassistant.components.sensor import SensorEntity
from homeassistant.const import ATTR_ATTRIBUTION
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    ATTR_BASE_PRICE,
    ATTR_BRAND,
    ATTR_CATEGORY,
    ATTR_DISCOUNTS,
    ATTR_LEAFLET_URL,
    ATTR_PICTURE,
    ATTR_PRODUCT,
    ATTR_VALID_UNTIL,
    ATTR_CALENDAR_WEEK,
    ATTRIBUTION,
    DOMAIN,
    STORE_PAGE_URL,
)
from .coordinator import KauflandDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)

_WEEK_SENSOR_SPECS: tuple[dict[str, str], ...] = (
    {
        "key": "current",
        "name": "Angebote",
        "icon": "mdi:cart-percent",
        "data_key": "discounts",
        "url_key": "leaflet_url",
        "valid_until_key": "valid_until",
        "week_key": "current_week",
        "pages_key": "pages",
        "title_key": "flyer_title",
        "pdf_key": "pdf_url",
    },
    {
        "key": "next",
        "name": "Nächste Woche",
        "icon": "mdi:calendar-arrow-right",
        "data_key": "next_discounts",
        "url_key": "next_leaflet_url",
        "valid_until_key": "next_valid_until",
        "week_key": "next_week",
        "pages_key": "next_pages",
        "title_key": "next_flyer_title",
        "pdf_key": "next_pdf_url",
    },
    {
        "key": "preview",
        "name": "Vorschau",
        "icon": "mdi:calendar-clock",
        "data_key": "preview_discounts",
        "url_key": "preview_leaflet_url",
        "valid_until_key": "preview_valid_until",
        "week_key": "preview_week",
        "pages_key": "preview_pages",
        "title_key": "preview_flyer_title",
        "pdf_key": "preview_pdf_url",
    },
)


def _coordinator_for_entry(
    hass: HomeAssistant, entry: config_entries.ConfigEntry
) -> KauflandDataUpdateCoordinator:
    """Return the coordinator stored for a config entry."""
    coordinator = getattr(entry, "runtime_data", None)
    if isinstance(coordinator, KauflandDataUpdateCoordinator):
        return coordinator
    return hass.data[DOMAIN][entry.entry_id]


def build_device_info(coordinator: KauflandDataUpdateCoordinator) -> DeviceInfo:
    """Return the shared device description for all entities of a store."""
    fallback_url = STORE_PAGE_URL.format(store_number=coordinator.store_number)
    return DeviceInfo(
        identifiers={(DOMAIN, coordinator.device_identifier)},
        name=f"Kaufland Filiale {coordinator.store_number}",
        manufacturer="Kaufland",
        model=f"Prospekt ({coordinator.region_code})",
        configuration_url=coordinator.current_url or fallback_url,
    )


class KauflandBaseEntity(CoordinatorEntity[KauflandDataUpdateCoordinator]):
    """Base entity bound to a Kaufland coordinator and device."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: KauflandDataUpdateCoordinator) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)

    @property
    def device_info(self) -> DeviceInfo:
        """Return fresh device info, including the current weekly leaflet URL."""
        return build_device_info(self.coordinator)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: config_entries.ConfigEntry,
    async_add_entities: Any,
) -> None:
    """Set up Kaufland weekly offer sensors."""
    coordinator = _coordinator_for_entry(hass, entry)
    entities: list[SensorEntity] = [
        KauflandWeekSensor(coordinator, spec) for spec in _WEEK_SENSOR_SPECS
    ]

    active_filter_ids: set[str] = set()
    for raw_filter in coordinator.product_filters:
        clean_filter = str(raw_filter).strip()
        if not clean_filter:
            continue
        slug = re.sub(r"[^a-z0-9_-]+", "_", clean_filter.lower()).strip("_")
        if not slug:
            slug = hashlib.sha1(clean_filter.casefold().encode()).hexdigest()[:8]
        unique_id = f"{coordinator.device_identifier}_filter_{slug}"
        if unique_id in active_filter_ids:
            _LOGGER.debug("Skipping duplicate product filter %s", clean_filter)
            continue
        active_filter_ids.add(unique_id)
        entities.append(KauflandProductFilterSensor(coordinator, clean_filter))

    # Remove filter entities that are no longer configured in the options.
    ent_reg = er.async_get(hass)
    prefix = f"{coordinator.device_identifier}_filter_"
    for entity in er.async_entries_for_config_entry(ent_reg, entry.entry_id):
        if (
            entity.domain == "sensor"
            and entity.unique_id.startswith(prefix)
            and entity.unique_id not in active_filter_ids
        ):
            ent_reg.async_remove(entity.entity_id)
            _LOGGER.debug("Removed stale filter sensor %s", entity.entity_id)

    async_add_entities(entities, update_before_add=False)


class KauflandWeekSensor(KauflandBaseEntity, SensorEntity):
    """Sensor showing the number of offers in one calendar week."""

    _attr_native_unit_of_measurement = "items"
    _unrecorded_attributes = frozenset({ATTR_DISCOUNTS})

    def __init__(
        self,
        coordinator: KauflandDataUpdateCoordinator,
        spec: dict[str, str],
    ) -> None:
        """Initialize the weekly sensor."""
        super().__init__(coordinator)
        self._spec = spec
        self._attr_name = spec["name"]
        self._attr_icon = spec["icon"]
        self._attr_unique_id = f"{coordinator.device_identifier}_{spec['key']}"

    def _offers(self) -> list[dict[str, Any]]:
        """Return the offers for this week."""
        data = self.coordinator.data or {}
        offers = data.get(self._spec["data_key"])
        return offers if isinstance(offers, list) else []

    @property
    def native_value(self) -> int:
        """Return the number of offers."""
        return len(self._offers())

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return offers, validity and leaflet link."""
        data = self.coordinator.data or {}
        return {
            ATTR_DISCOUNTS: self._offers(),
            ATTR_VALID_UNTIL: data.get(self._spec["valid_until_key"], ""),
            ATTR_LEAFLET_URL: data.get(self._spec["url_key"], ""),
            ATTR_CALENDAR_WEEK: data.get(self._spec["week_key"]),
            "flyer_title": data.get(self._spec["title_key"], ""),
            "pdf_url": data.get(self._spec["pdf_key"], ""),
            "pages": data.get(self._spec["pages_key"], 0),
            "region_code": data.get("region_code", self.coordinator.region_code),
            "store_number": data.get("store_number", self.coordinator.store_number),
            "store_name": data.get("store_name", self.coordinator.store_name),
            ATTR_ATTRIBUTION: ATTRIBUTION,
        }


class KauflandProductFilterSensor(KauflandBaseEntity, SensorEntity):
    """Sensor showing the best matching current offer for a keyword."""

    _attr_icon = "mdi:tag-search"

    def __init__(
        self,
        coordinator: KauflandDataUpdateCoordinator,
        product_filter: str,
    ) -> None:
        """Initialize the product filter sensor."""
        super().__init__(coordinator)
        self.product_filter = product_filter
        slug = re.sub(r"[^a-z0-9_-]+", "_", product_filter.lower()).strip("_")
        if not slug:
            slug = hashlib.sha1(product_filter.casefold().encode()).hexdigest()[:8]
        self._attr_name = f"Filter {product_filter}"
        self._attr_unique_id = (
            f"{coordinator.device_identifier}_filter_{slug}"
        )

    def _get_matches(self) -> list[dict[str, Any]]:
        """Return current offers matching the filter keyword."""
        data = self.coordinator.data or {}
        offers = data.get("discounts") or data.get("current_discounts") or []
        needle = self.product_filter.casefold()
        matches: list[dict[str, Any]] = []
        for offer in offers:
            if not isinstance(offer, dict):
                continue
            haystack = " ".join(
                str(offer.get(key) or "")
                for key in (
                    ATTR_PRODUCT,
                    "title",
                    ATTR_BRAND,
                    ATTR_CATEGORY,
                    "description",
                )
            ).casefold()
            if needle in haystack:
                matches.append(offer)
        return matches

    @staticmethod
    def _parse_price(price_value: Any) -> float | None:
        """Parse a German or English price string into a float."""
        price_text = str(price_value or "").strip()
        if not price_text:
            return None
        match = re.search(r"(\d+(?:[.,]\d+)?)", price_text.replace(" ", ""))
        if not match:
            return None
        try:
            return float(match.group(1).replace(",", "."))
        except ValueError:
            return None

    def _get_best_match(
        self, matches: list[dict[str, Any]]
    ) -> dict[str, Any] | None:
        """Return the matching offer with the lowest price."""
        if not matches:
            return None
        best_item: dict[str, Any] | None = None
        best_price = float("inf")
        for item in matches:
            price = self._parse_price(item.get("price"))
            if price is not None and price < best_price:
                best_price = price
                best_item = item
        return best_item or matches[0]

    @property
    def native_value(self) -> str:
        """Return the best matching price or 'Nicht im Angebot'."""
        matches = self._get_matches()
        if not matches:
            return "Nicht im Angebot"
        best = self._get_best_match(matches)
        if best and best.get("price"):
            return str(best["price"])
        return "Im Angebot"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return filter matches and best offer details."""
        matches = self._get_matches()
        best = self._get_best_match(matches)
        data = self.coordinator.data or {}
        valid_until = (
            best.get("valid_until")
            if best and best.get("valid_until")
            else data.get("valid_until")
        )
        return {
            "filter": self.product_filter,
            "on_sale": bool(matches),
            "match_count": len(matches),
            "best_price": best.get("price") if best else None,
            ATTR_BASE_PRICE: best.get(ATTR_BASE_PRICE) if best else None,
            "product_title": best.get("product") if best else None,
            "brand": best.get(ATTR_BRAND) if best else None,
            ATTR_CATEGORY: best.get(ATTR_CATEGORY) if best else None,
            "valid_until": valid_until,
            ATTR_PICTURE: best.get(ATTR_PICTURE) if best else None,
            "matches": matches,
            ATTR_ATTRIBUTION: ATTRIBUTION,
        }
