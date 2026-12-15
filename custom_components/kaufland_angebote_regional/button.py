"""Button platform for the Kaufland-Angebote-Regional integration."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant import config_entries
from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .coordinator import KauflandDataUpdateCoordinator
from .sensor import KauflandBaseEntity

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: config_entries.ConfigEntry,
    async_add_entities: Any,
) -> None:
    """Set up the Kaufland force-update button."""
    coordinator = getattr(entry, "runtime_data", None)
    if not isinstance(coordinator, KauflandDataUpdateCoordinator):
        coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([KauflandForceUpdateButton(coordinator)], update_before_add=False)


class KauflandForceUpdateButton(KauflandBaseEntity, ButtonEntity):
    """Button to manually trigger a Kaufland leaflet refresh."""

    _attr_icon = "mdi:refresh"
    _attr_entity_registry_enabled_default = False

    def __init__(self, coordinator: KauflandDataUpdateCoordinator) -> None:
        """Initialize the button."""
        super().__init__(coordinator)
        self._attr_name = "Aktualisierung erzwingen"
        self._attr_unique_id = f"{coordinator.device_identifier}_force_update"

    async def async_press(self) -> None:
        """Fetch new leaflet data immediately."""
        _LOGGER.info(
            "Manual Kaufland refresh triggered for %s", self.coordinator.entry_key
        )
        await self.coordinator.async_force_refresh()
