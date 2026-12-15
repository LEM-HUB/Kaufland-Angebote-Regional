"""Diagnostics support for the Kaufland-Angebote-Regional integration."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from . import get_coordinator


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry (no credentials are stored)."""
    coordinator = get_coordinator(hass, entry)
    data = coordinator.data or {}

    return {
        "entry": {
            "entry_id": entry.entry_id,
            "version": entry.version,
            "domain": entry.domain,
            "title": entry.title,
            "data": dict(entry.data),
            "options": dict(entry.options),
        },
        "coordinator": {
            "region_code": coordinator.region_code,
            "store_number": coordinator.store_number,
            "store_name": coordinator.store_name,
            "consecutive_failures": coordinator._consecutive_failures,  # noqa: SLF001
            "last_success": coordinator._last_success.isoformat()  # noqa: SLF001
            if coordinator._last_success  # noqa: SLF001
            else None,
            "backoff_until": coordinator._backoff_until.isoformat()  # noqa: SLF001
            if coordinator._backoff_until  # noqa: SLF001
            else None,
            "has_data": coordinator.data is not None,
            "current_week": data.get("current_week"),
            "next_week": data.get("next_week"),
            "preview_week": data.get("preview_week"),
            "leaflet_identifier": data.get("leaflet_identifier"),
            "leaflet_url": data.get("leaflet_url"),
            "next_leaflet_url": data.get("next_leaflet_url"),
            "preview_leaflet_url": data.get("preview_leaflet_url"),
            "valid_until": data.get("valid_until"),
            "pages": data.get("pages", 0),
            "current_offers_count": len(data.get("discounts", [])),
            "next_offers_count": len(data.get("next_discounts", [])),
            "preview_offers_count": len(data.get("preview_discounts", [])),
            "price_enrichment": data.get("price_enrichment", False),
        },
    }
