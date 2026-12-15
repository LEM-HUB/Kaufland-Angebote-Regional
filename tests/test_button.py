"""Tests for the Kaufland-Angebote-Regional force-update button."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.kaufland_angebote_regional.button import KauflandForceUpdateButton
from custom_components.kaufland_angebote_regional.const import (
    CONF_REGION_CODE,
    CONF_STORE_NUMBER,
    DOMAIN,
)
from custom_components.kaufland_angebote_regional.coordinator import (
    KauflandDataUpdateCoordinator,
)


async def test_force_update_button_press(hass: HomeAssistant) -> None:
    """Pressing the button triggers a forced coordinator refresh."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={CONF_REGION_CODE: "KDZ1", CONF_STORE_NUMBER: "1980"},
        unique_id=f"{DOMAIN}_kdz1_1980",
    )
    entry.add_to_hass(hass)
    coordinator = KauflandDataUpdateCoordinator(hass, entry)
    coordinator.current_url = (
        "https://leaflets.kaufland.com/de-DE/DE_de_KDZ1_1980_D51-P/view/flyer/page/1"
    )

    button = KauflandForceUpdateButton(coordinator)
    assert button.name == "Aktualisierung erzwingen"
    assert button.unique_id == f"{DOMAIN}_kdz1_1980_force_update"
    assert button.entity_registry_enabled_default is False
    assert button.device_info["name"] == "Kaufland Filiale 1980"

    with patch.object(
        coordinator, "async_force_refresh", new=AsyncMock()
    ) as force_refresh:
        await button.async_press()
        force_refresh.assert_awaited_once()


async def test_force_refresh_bypasses_cache(hass: HomeAssistant) -> None:
    """The forced refresh clears backoff and calls async_refresh."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={CONF_REGION_CODE: "KDZ1", CONF_STORE_NUMBER: "1980"},
        unique_id=f"{DOMAIN}_kdz1_1980",
    )
    entry.add_to_hass(hass)
    coordinator = KauflandDataUpdateCoordinator(hass, entry)
    coordinator._backoff_until = object()  # type: ignore[assignment]

    with patch.object(coordinator, "async_refresh", new=AsyncMock()) as refresh:
        await coordinator.async_force_refresh()

    refresh.assert_awaited_once()
    assert coordinator._backoff_until is None
    assert coordinator._force_refresh is False
