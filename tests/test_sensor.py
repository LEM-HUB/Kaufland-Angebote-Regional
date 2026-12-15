"""Tests for the Kaufland-Angebote-Regional sensors."""

from __future__ import annotations

import json
from pathlib import Path

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.kaufland_angebote_regional import api
from custom_components.kaufland_angebote_regional import sensor as sensor_platform
from custom_components.kaufland_angebote_regional.const import (
    CONF_PRODUCT_FILTERS,
    CONF_REGION_CODE,
    CONF_STORE_NUMBER,
    DOMAIN,
)
from custom_components.kaufland_angebote_regional.coordinator import (
    KauflandDataUpdateCoordinator,
)
from custom_components.kaufland_angebote_regional.sensor import (
    KauflandProductFilterSensor,
    KauflandWeekSensor,
    build_device_info,
)

FIXTURES = Path(__file__).parent / "fixtures"
LEAFLET_URL = (
    "https://leaflets.kaufland.com/de-DE/DE_de_KDZ1_1980_D51-P/view/flyer/page/1"
)


def _build_coordinator(
    hass: HomeAssistant, filters: list[str] | None = None
) -> tuple[MockConfigEntry, KauflandDataUpdateCoordinator, list[dict]]:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Kaufland 1980 (KDZ1)",
        data={CONF_REGION_CODE: "KDZ1", CONF_STORE_NUMBER: "1980"},
        options={CONF_PRODUCT_FILTERS: filters or []},
        unique_id=f"{DOMAIN}_kdz1_1980",
    )
    entry.add_to_hass(hass)
    coordinator = KauflandDataUpdateCoordinator(hass, entry)

    flyer = json.loads((FIXTURES / "flyer.json").read_text(encoding="utf-8"))["flyer"]
    offers_html = (FIXTURES / "offers.html").read_text(encoding="utf-8")
    offer_index = api.index_offers_by_klNr(api.parse_offers_overview(offers_html))
    offers = api.parse_flyer_offers(flyer, offer_index)

    coordinator.data = {
        "region_code": "KDZ1",
        "store_number": "1980",
        "store_name": "Kaufland Teststadt",
        "current_week": 51,
        "next_week": 52,
        "preview_week": 53,
        "leaflet_url": LEAFLET_URL,
        "next_leaflet_url": "",
        "preview_leaflet_url": "",
        "flyer_title": "13.12.2026 - 19.12.2026",
        "next_flyer_title": "",
        "preview_flyer_title": "",
        "pdf_url": "https://example.test/prospekt-1980-kw51.pdf",
        "next_pdf_url": "",
        "preview_pdf_url": "",
        "valid_until": "2026-12-19",
        "next_valid_until": "",
        "preview_valid_until": "",
        "pages": 2,
        "next_pages": 0,
        "preview_pages": 0,
        "discounts": offers,
        "current_discounts": offers,
        "next_discounts": [],
        "preview_discounts": [],
    }
    coordinator.current_url = LEAFLET_URL
    coordinator.store_name = "Kaufland Teststadt"

    try:
        entry.runtime_data = coordinator
    except AttributeError:
        pass
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    return entry, coordinator, offers


def test_week_sensor_current_week(hass: HomeAssistant) -> None:
    """The current-week sensor reports count and leaflet attributes."""
    _, coordinator, offers = _build_coordinator(hass)
    sensor = KauflandWeekSensor(coordinator, sensor_platform._WEEK_SENSOR_SPECS[0])

    assert sensor.name == "Angebote"
    assert sensor.icon == "mdi:cart-percent"
    assert sensor.unique_id == f"{DOMAIN}_kdz1_1980_current"
    assert sensor.native_value == 2

    attrs = sensor.extra_state_attributes
    assert attrs["discounts"] == offers
    assert attrs["valid_until"] == "2026-12-19"
    assert attrs["leaflet_url"] == LEAFLET_URL
    assert attrs["calendar_week"] == 51
    assert attrs["flyer_title"] == "13.12.2026 - 19.12.2026"
    assert attrs["pdf_url"] == "https://example.test/prospekt-1980-kw51.pdf"
    assert attrs["pages"] == 2
    assert attrs["region_code"] == "KDZ1"
    assert attrs["store_number"] == "1980"
    assert attrs["store_name"] == "Kaufland Teststadt"
    assert "Kaufland" in attrs["attribution"]


def test_week_sensor_next_and_preview_empty(hass: HomeAssistant) -> None:
    """Next and preview sensors show zero when no leaflet exists."""
    _, coordinator, _ = _build_coordinator(hass)

    next_sensor = KauflandWeekSensor(
        coordinator, sensor_platform._WEEK_SENSOR_SPECS[1]
    )
    preview_sensor = KauflandWeekSensor(
        coordinator, sensor_platform._WEEK_SENSOR_SPECS[2]
    )

    assert next_sensor.name == "Nächste Woche"
    assert next_sensor.native_value == 0
    assert next_sensor.extra_state_attributes["discounts"] == []
    assert next_sensor.extra_state_attributes["leaflet_url"] == ""
    assert next_sensor.extra_state_attributes["calendar_week"] == 52

    assert preview_sensor.name == "Vorschau"
    assert preview_sensor.native_value == 0
    assert preview_sensor.extra_state_attributes["calendar_week"] == 53


def test_device_info(hass: HomeAssistant) -> None:
    """Device info groups all entities under one store device."""
    _, coordinator, _ = _build_coordinator(hass)
    info = build_device_info(coordinator)

    assert info["identifiers"] == {(DOMAIN, f"{DOMAIN}_kdz1_1980")}
    assert info["name"] == "Kaufland Filiale 1980"
    assert info["manufacturer"] == "Kaufland"
    assert info["model"] == "Prospekt (KDZ1)"
    assert info["configuration_url"] == LEAFLET_URL


def test_product_filter_sensor_matches_and_price(hass: HomeAssistant) -> None:
    """Filter sensor finds matches, picks the cheapest price and exposes attributes."""
    _, coordinator, _ = _build_coordinator(hass)

    sensor = KauflandProductFilterSensor(coordinator, "Prodomo")
    assert sensor.name == "Filter Prodomo"
    assert sensor.unique_id == f"{DOMAIN}_kdz1_1980_filter_prodomo"
    assert sensor.native_value == "5,49 €"
    attrs = sensor.extra_state_attributes
    assert attrs["filter"] == "Prodomo"
    assert attrs["on_sale"] is True
    assert attrs["match_count"] == 1
    assert attrs["best_price"] == "5,49 €"
    assert attrs["product_title"] == "DALLMAYR Prodomo"
    assert attrs["category"] == "Kaffee, Tee, Süßwaren, Knabberartikel"
    assert attrs["valid_until"] == "2026-12-19"
    assert attrs["picture_link"] == "https://example.test/images/dallmayr.jpg"
    assert len(attrs["matches"]) == 1


def test_product_filter_sensor_searches_category_case_insensitively(
    hass: HomeAssistant,
) -> None:
    """Filter matches category names and ignores case."""
    _, coordinator, _ = _build_coordinator(hass)
    sensor = KauflandProductFilterSensor(coordinator, "KAFFEE")
    assert sensor.native_value == "5,49 €"
    assert sensor.extra_state_attributes["match_count"] == 1


def test_product_filter_sensor_no_match(hass: HomeAssistant) -> None:
    """Filter sensor reports 'Nicht im Angebot' when nothing matches."""
    _, coordinator, _ = _build_coordinator(hass)
    sensor = KauflandProductFilterSensor(coordinator, "Butter")
    assert sensor.native_value == "Nicht im Angebot"
    attrs = sensor.extra_state_attributes
    assert attrs["on_sale"] is False
    assert attrs["match_count"] == 0
    assert attrs["best_price"] is None
    assert attrs["matches"] == []


def test_product_filter_sensor_picks_lowest_price(hass: HomeAssistant) -> None:
    """With multiple matches, the sensor reports the lowest price."""
    _, coordinator, _ = _build_coordinator(hass)
    offers = coordinator.data["discounts"]
    extra = dict(offers[0])
    extra["product"] = "Prodomo Angebot"
    extra["title"] = "Prodomo Angebot"
    extra["price"] = "3,99 €"
    coordinator.data["discounts"] = [*offers, extra]

    sensor = KauflandProductFilterSensor(coordinator, "Prodomo")
    assert sensor.native_value == "3,99 €"
    assert sensor.extra_state_attributes["match_count"] == 2


def test_product_filter_sensor_price_parser(hass: HomeAssistant) -> None:
    """German and English price strings are parsed for comparison."""
    assert KauflandProductFilterSensor._parse_price("1,99 €") == 1.99
    assert KauflandProductFilterSensor._parse_price("2.49 €") == 2.49
    assert KauflandProductFilterSensor._parse_price("") is None
    assert KauflandProductFilterSensor._parse_price("kein Preis") is None


async def test_sensor_platform_creates_and_cleans_entities(hass: HomeAssistant) -> None:
    """Platform setup creates week and filter sensors and removes stale filters."""
    entry, coordinator, _ = _build_coordinator(hass, filters=["Butter", "Kaffee"])

    ent_reg = er.async_get(hass)
    stale = ent_reg.async_get_or_create(
        "sensor",
        DOMAIN,
        f"{coordinator.device_identifier}_filter_alt",
        config_entry=entry,
        suggested_object_id="kaufland_filter_alt",
    )
    assert ent_reg.async_get(stale.entity_id) is not None

    added = []

    def add_entities(entities, update_before_add=False):
        added.extend(entities)

    await sensor_platform.async_setup_entry(hass, entry, add_entities)

    assert len(added) == 5
    names = {entity.name for entity in added}
    assert names == {"Angebote", "Nächste Woche", "Vorschau", "Filter Butter", "Filter Kaffee"}
    assert ent_reg.async_get(stale.entity_id) is None
    assert f"{coordinator.device_identifier}_filter_butter" in {
        entity.unique_id for entity in added
    }
