"""Tests for the Kaufland-Angebote-Regional diagnostics."""

from __future__ import annotations

import datetime

from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.kaufland_angebote_regional.const import (
    CONF_PRODUCT_FILTERS,
    CONF_REGION_CODE,
    CONF_STORE_NUMBER,
    CONF_UPDATE_INTERVAL,
    DOMAIN,
)
from custom_components.kaufland_angebote_regional.coordinator import (
    KauflandDataUpdateCoordinator,
)
from custom_components.kaufland_angebote_regional.diagnostics import (
    async_get_config_entry_diagnostics,
)

LEAFLET_URL = (
    "https://leaflets.kaufland.com/de-DE/DE_de_KDZ1_1980_D51-P/view/flyer/page/1"
)


async def test_diagnostics(hass: HomeAssistant) -> None:
    """Diagnostics include entry, coordinator state and offer counts."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Kaufland 1980 (KDZ1)",
        data={CONF_REGION_CODE: "KDZ1", CONF_STORE_NUMBER: "1980"},
        options={CONF_UPDATE_INTERVAL: 12, CONF_PRODUCT_FILTERS: ["Butter"]},
        unique_id=f"{DOMAIN}_kdz1_1980",
    )
    entry.add_to_hass(hass)
    coordinator = KauflandDataUpdateCoordinator(hass, entry)
    coordinator.store_name = "Kaufland Teststadt"
    coordinator.data = {
        "current_week": 51,
        "next_week": 52,
        "preview_week": 53,
        "leaflet_identifier": "DE_de_KDZ1_1980_D51-P",
        "leaflet_url": LEAFLET_URL,
        "next_leaflet_url": "",
        "preview_leaflet_url": "",
        "valid_until": "2026-12-19",
        "pages": 126,
        "discounts": [{"product": "A"}, {"product": "B"}],
        "next_discounts": [],
        "preview_discounts": [{"product": "C"}],
        "price_enrichment": True,
    }
    coordinator._last_success = datetime.datetime(
        2026, 12, 15, 12, 0, tzinfo=datetime.timezone.utc
    )
    try:
        entry.runtime_data = coordinator
    except AttributeError:
        pass
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator

    diagnostics = await async_get_config_entry_diagnostics(hass, entry)

    assert diagnostics["entry"]["title"] == "Kaufland 1980 (KDZ1)"
    assert diagnostics["entry"]["data"] == {
        CONF_REGION_CODE: "KDZ1",
        CONF_STORE_NUMBER: "1980",
    }
    assert diagnostics["entry"]["options"] == {
        CONF_UPDATE_INTERVAL: 12,
        CONF_PRODUCT_FILTERS: ["Butter"],
    }
    coord = diagnostics["coordinator"]
    assert coord["region_code"] == "KDZ1"
    assert coord["store_number"] == "1980"
    assert coord["store_name"] == "Kaufland Teststadt"
    assert coord["current_week"] == 51
    assert coord["leaflet_identifier"] == "DE_de_KDZ1_1980_D51-P"
    assert coord["leaflet_url"] == LEAFLET_URL
    assert coord["current_offers_count"] == 2
    assert coord["next_offers_count"] == 0
    assert coord["preview_offers_count"] == 1
    assert coord["pages"] == 126
    assert coord["price_enrichment"] is True
    assert coord["last_success"] == "2026-12-15T12:00:00+00:00"
    assert coord["has_data"] is True
