"""Kaufland-Angebote-Regional – Home Assistant custom integration."""

from __future__ import annotations

from typing import Any

from homeassistant import config_entries, core
from homeassistant.helpers import config_validation as cv

from .const import DOMAIN, PLATFORMS
from .coordinator import KauflandDataUpdateCoordinator

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup_entry(
    hass: core.HomeAssistant, entry: config_entries.ConfigEntry
) -> bool:
    """Set up Kaufland-Angebote-Regional from a config entry."""
    coordinator = KauflandDataUpdateCoordinator(hass, entry)
    await coordinator.async_load_cache()

    # Keep both entry.runtime_data (modern HA) and hass.data (compatibility)
    # in sync so platforms and diagnostics work across HA versions.
    try:
        entry.runtime_data = coordinator  # type: ignore[attr-defined]
    except AttributeError:
        pass
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator

    await coordinator.async_config_entry_first_refresh()

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_update_options))
    return True


async def _async_update_options(
    hass: core.HomeAssistant, entry: config_entries.ConfigEntry
) -> None:
    """Reload the entry when options change."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(
    hass: core.HomeAssistant, entry: config_entries.ConfigEntry
) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
    return unload_ok


def get_coordinator(
    hass: core.HomeAssistant, entry: config_entries.ConfigEntry
) -> KauflandDataUpdateCoordinator:
    """Return the coordinator for a config entry."""
    coordinator: Any = getattr(entry, "runtime_data", None)
    if isinstance(coordinator, KauflandDataUpdateCoordinator):
        return coordinator
    return hass.data[DOMAIN][entry.entry_id]
