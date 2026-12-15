"""Integration setup and unload tests for Kaufland-Angebote-Regional."""

from __future__ import annotations

import datetime
import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.kaufland_angebote_regional import api
from custom_components.kaufland_angebote_regional.const import (
    CONF_PRODUCT_FILTERS,
    CONF_REGION_CODE,
    CONF_STORE_NUMBER,
    CONF_UPDATE_INTERVAL,
    DOMAIN,
)

FIXTURES = Path(__file__).parent / "fixtures"
FIXED_NOW = datetime.datetime(2026, 12, 15, 12, 0, tzinfo=datetime.timezone.utc)
LEAFLET_URL = (
    "https://leaflets.kaufland.com/de-DE/DE_de_KDZ1_1980_D51-P/view/flyer/page/1"
)

STORE_PAGE_PATH = "custom_components.kaufland_angebote_regional.coordinator.api.async_fetch_store_page"
FLYER_PATH = "custom_components.kaufland_angebote_regional.coordinator.api.async_fetch_flyer"
OVERVIEW_PATH = "custom_components.kaufland_angebote_regional.coordinator.api.async_fetch_offers_overview"
NOW_PATH = "custom_components.kaufland_angebote_regional.coordinator.dt_util.now"


async def test_setup_creates_entities_device_and_unloads(hass: HomeAssistant) -> None:
    """Full setup creates week sensors, filter sensor and the store device."""
    store_html = (FIXTURES / "store_page.html").read_text(encoding="utf-8")
    flyer_payload = json.loads((FIXTURES / "flyer.json").read_text(encoding="utf-8"))
    offers_html = (FIXTURES / "offers.html").read_text(encoding="utf-8")

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Kaufland 1980 (KDZ1)",
        data={CONF_REGION_CODE: "KDZ1", CONF_STORE_NUMBER: "1980"},
        options={CONF_UPDATE_INTERVAL: 12, CONF_PRODUCT_FILTERS: ["Prodomo"]},
        unique_id=f"{DOMAIN}_kdz1_1980",
    )
    entry.add_to_hass(hass)

    async def fake_fetch_flyer(session, identifier):
        if identifier == "DE_de_KDZ1_1980_D51-P":
            return flyer_payload
        raise api.KauflandFlyerNotFoundError(identifier)

    with (
        patch(NOW_PATH, return_value=FIXED_NOW),
        patch(STORE_PAGE_PATH, new=AsyncMock(return_value=store_html)),
        patch(FLYER_PATH, side_effect=fake_fetch_flyer),
        patch(OVERVIEW_PATH, new=AsyncMock(return_value=offers_html)),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        assert entry.state is ConfigEntryState.LOADED

        current = hass.states.get("sensor.kaufland_filiale_1980_angebote")
        assert current is not None
        assert current.state == "2"
        assert current.attributes["valid_until"] == "2026-12-19"
        assert current.attributes["leaflet_url"] == LEAFLET_URL
        assert current.attributes["calendar_week"] == 51
        assert len(current.attributes["discounts"]) == 2

        next_week = hass.states.get("sensor.kaufland_filiale_1980_nachste_woche")
        assert next_week is not None
        assert next_week.state == "0"

        preview = hass.states.get("sensor.kaufland_filiale_1980_vorschau")
        assert preview is not None
        assert preview.state == "0"

        product_filter = hass.states.get(
            "sensor.kaufland_filiale_1980_filter_prodomo"
        )
        assert product_filter is not None
        assert product_filter.state == "5,49 €"
        assert product_filter.attributes["on_sale"] is True

        device = dr.async_get(hass).async_get_device(
            identifiers={(DOMAIN, f"{DOMAIN}_kdz1_1980")}
        )
        assert device is not None
        assert device.name == "Kaufland Filiale 1980"
        assert device.manufacturer == "Kaufland"
        assert device.configuration_url == LEAFLET_URL

        ent_reg = er.async_get(hass)
        button_id = ent_reg.async_get_entity_id(
            "button", DOMAIN, f"{DOMAIN}_kdz1_1980_force_update"
        )
        assert button_id is not None

        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()
        assert entry.state is ConfigEntryState.NOT_LOADED
        state = hass.states.get("sensor.kaufland_filiale_1980_angebote")
        assert state is None or state.state == "unavailable"
