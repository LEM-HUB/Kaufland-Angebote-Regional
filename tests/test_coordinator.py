"""Tests for the Kaufland-Angebote-Regional coordinator."""

from __future__ import annotations

import datetime
import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import UpdateFailed
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.kaufland_angebote_regional import api
from custom_components.kaufland_angebote_regional.const import (
    CONF_REGION_CODE,
    CONF_STORE_NUMBER,
    CONF_UPDATE_INTERVAL,
    DOMAIN,
)
from custom_components.kaufland_angebote_regional.coordinator import (
    KauflandDataUpdateCoordinator,
)

FIXTURES = Path(__file__).parent / "fixtures"
FIXED_NOW = datetime.datetime(2026, 12, 15, 12, 0, tzinfo=datetime.timezone.utc)
FIXED_SUNDAY = datetime.datetime(2026, 12, 13, 12, 0, tzinfo=datetime.timezone.utc)
LEAFLET_URL = (
    "https://leaflets.kaufland.com/de-DE/DE_de_KDZ1_1980_D51-P/view/flyer/page/1"
)

STORE_PAGE_PATH = "custom_components.kaufland_angebote_regional.coordinator.api.async_fetch_store_page"
FLYER_PATH = "custom_components.kaufland_angebote_regional.coordinator.api.async_fetch_flyer"
OVERVIEW_PATH = "custom_components.kaufland_angebote_regional.coordinator.api.async_fetch_offers_overview"
NOW_PATH = "custom_components.kaufland_angebote_regional.coordinator.dt_util.now"


def _load_fixtures() -> tuple[str, dict, str]:
    store_html = (FIXTURES / "store_page.html").read_text(encoding="utf-8")
    flyer_payload = json.loads((FIXTURES / "flyer.json").read_text(encoding="utf-8"))
    offers_html = (FIXTURES / "offers.html").read_text(encoding="utf-8")
    return store_html, flyer_payload, offers_html


def _make_coordinator(
    hass: HomeAssistant, *, initial_data: dict | None = None
) -> KauflandDataUpdateCoordinator:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Kaufland 1980 (KDZ1)",
        data={CONF_REGION_CODE: "KDZ1", CONF_STORE_NUMBER: "1980"},
        options={CONF_UPDATE_INTERVAL: 12},
        unique_id=f"{DOMAIN}_kdz1_1980",
    )
    entry.add_to_hass(hass)
    coordinator = KauflandDataUpdateCoordinator(hass, entry)
    if initial_data is not None:
        coordinator.data = initial_data
    return coordinator


async def test_fetch_all_current_week(hass: HomeAssistant) -> None:
    """Store page, flyer and price overview produce current-week data."""
    store_html, flyer_payload, offers_html = _load_fixtures()
    coordinator = _make_coordinator(hass)

    calls: list[str] = []

    async def fake_fetch_flyer(session, identifier):
        calls.append(identifier)
        if identifier == "DE_de_KDZ1_1980_D51-P":
            return flyer_payload
        raise api.KauflandFlyerNotFoundError(identifier)

    with (
        patch(NOW_PATH, return_value=FIXED_NOW),
        patch(STORE_PAGE_PATH, new=AsyncMock(return_value=store_html)),
        patch(FLYER_PATH, side_effect=fake_fetch_flyer),
        patch(OVERVIEW_PATH, new=AsyncMock(return_value=offers_html)),
    ):
        data = await coordinator._async_fetch_all(AsyncMock())

    assert calls == ["DE_de_KDZ1_1980_D51-P"]
    assert data["region_code"] == "KDZ1"
    assert data["store_number"] == "1980"
    assert data["store_name"] == "Kaufland Teststadt"
    assert data["current_week"] == 51
    assert data["next_week"] == 52
    assert data["preview_week"] == 53
    assert data["leaflet_identifier"] == "DE_de_KDZ1_1980_D51-P"
    assert data["leaflet_url"] == LEAFLET_URL
    assert data["next_leaflet_url"] == ""
    assert data["preview_leaflet_url"] == ""
    assert data["valid_until"] == "2026-12-19"
    assert data["pages"] == 2
    assert len(data["discounts"]) == 2
    assert data["discounts"][0]["product"] == "DALLMAYR Prodomo"
    assert data["discounts"][0]["price"] == "5,49 €"
    assert data["next_discounts"] == []
    assert data["preview_discounts"] == []
    assert data["price_enrichment"] is True
    assert coordinator.current_url == LEAFLET_URL
    assert coordinator.store_name == "Kaufland Teststadt"


async def test_fetch_all_sunday_resolves_new_leaflet_week(hass: HomeAssistant) -> None:
    """On Sunday the new leaflet week starts, although the ISO week is still old."""
    store_html, flyer_payload, offers_html = _load_fixtures()
    coordinator = _make_coordinator(hass)

    async def fake_fetch_flyer(session, identifier):
        if identifier == "DE_de_KDZ1_1980_D51-P":
            return flyer_payload
        raise api.KauflandFlyerNotFoundError(identifier)

    with (
        patch(NOW_PATH, return_value=FIXED_SUNDAY),
        patch(STORE_PAGE_PATH, new=AsyncMock(return_value=store_html)),
        patch(FLYER_PATH, side_effect=fake_fetch_flyer),
        patch(OVERVIEW_PATH, new=AsyncMock(return_value=offers_html)),
    ):
        data = await coordinator._async_fetch_all(AsyncMock())

    assert FIXED_SUNDAY.date().isocalendar().week == 50
    assert data["current_week"] == 51
    assert data["next_week"] == 52
    assert data["preview_week"] == 53
    assert data["leaflet_identifier"] == "DE_de_KDZ1_1980_D51-P"
    assert len(data["discounts"]) == 2


async def test_fetch_all_falls_back_to_direct_identifiers(hass: HomeAssistant) -> None:
    """When the store page lacks the current week, D{kw} and D{kw}-P are tried."""
    _, flyer_payload, offers_html = _load_fixtures()
    store_html = (
        "<html><head><title>Dein Kaufland Teststadt | Kaufland</title></head><body>"
        '<a href="https://leaflets.kaufland.com/de-DE/DE_de_KDZ1_1980_D50/ar/1980">'
        "Vorwoche</a></body></html>"
    )
    coordinator = _make_coordinator(hass)

    calls: list[str] = []

    async def fake_fetch_flyer(session, identifier):
        calls.append(identifier)
        if identifier == "DE_de_KDZ1_1980_D51-P":
            return flyer_payload
        raise api.KauflandFlyerNotFoundError(identifier)

    with (
        patch(NOW_PATH, return_value=FIXED_NOW),
        patch(STORE_PAGE_PATH, new=AsyncMock(return_value=store_html)),
        patch(FLYER_PATH, side_effect=fake_fetch_flyer),
        patch(OVERVIEW_PATH, new=AsyncMock(return_value=offers_html)),
    ):
        data = await coordinator._async_fetch_all(AsyncMock())

    assert calls == ["DE_de_KDZ1_1980_D51", "DE_de_KDZ1_1980_D51-P"]
    assert data["leaflet_identifier"] == "DE_de_KDZ1_1980_D51-P"
    assert data["leaflet_url"] == LEAFLET_URL
    assert len(data["discounts"]) == 2


async def test_fetch_all_next_and_preview_weeks(hass: HomeAssistant) -> None:
    """Next and preview flyers listed on the store page are fetched."""
    _, flyer_payload, offers_html = _load_fixtures()
    identifiers = [
        "DE_de_KDZ1_1980_D51-P",
        "DE_de_KDZ1_1980_D52",
        "DE_de_KDZ1_1980_D53-P",
    ]
    store_html = (
        "<html><head><title>Dein Kaufland Teststadt | Kaufland</title></head><body>"
        + "".join(
            f'<a href="https://leaflets.kaufland.com/de-DE/{identifier}/ar/1980">'
            f"{identifier}</a>"
            for identifier in identifiers
        )
        + "</body></html>"
    )
    coordinator = _make_coordinator(hass)
    calls: list[str] = []

    async def fake_fetch_flyer(session, identifier):
        calls.append(identifier)
        if identifier in identifiers:
            return flyer_payload
        raise api.KauflandFlyerNotFoundError(identifier)

    with (
        patch(NOW_PATH, return_value=FIXED_NOW),
        patch(STORE_PAGE_PATH, new=AsyncMock(return_value=store_html)),
        patch(FLYER_PATH, side_effect=fake_fetch_flyer),
        patch(OVERVIEW_PATH, new=AsyncMock(return_value=offers_html)),
    ):
        data = await coordinator._async_fetch_all(AsyncMock())

    assert calls == identifiers
    assert data["leaflet_identifier"] == "DE_de_KDZ1_1980_D51-P"
    assert data["next_leaflet_url"] == (
        "https://leaflets.kaufland.com/de-DE/DE_de_KDZ1_1980_D52/view/flyer/page/1"
    )
    assert data["preview_leaflet_url"] == (
        "https://leaflets.kaufland.com/de-DE/DE_de_KDZ1_1980_D53-P/view/flyer/page/1"
    )
    assert len(data["next_discounts"]) == 2
    assert len(data["preview_discounts"]) == 2


async def test_fetch_all_without_store_page_match_fails(hass: HomeAssistant) -> None:
    """Unknown store or region produces a Kaufland error."""
    coordinator = _make_coordinator(hass)
    with (
        patch(NOW_PATH, return_value=FIXED_NOW),
        patch(STORE_PAGE_PATH, new=AsyncMock(return_value="<html></html>")),
        patch(FLYER_PATH, new=AsyncMock()) as fetch_flyer,
        patch(OVERVIEW_PATH, new=AsyncMock()),
    ):
        with pytest.raises(api.KauflandStoreNotFoundError):
            await coordinator._async_fetch_all(AsyncMock())
    fetch_flyer.assert_not_awaited()


async def test_fetch_all_region_mismatch_fails(hass: HomeAssistant) -> None:
    """A store page with another regional code is rejected."""
    store_html = (
        "<html><a href=\"https://leaflets.kaufland.com/de-DE/"
        "DE_de_KDZ2_1980_D51-P/ar/1980\">x</a></html>"
    )
    coordinator = _make_coordinator(hass)
    with (
        patch(NOW_PATH, return_value=FIXED_NOW),
        patch(STORE_PAGE_PATH, new=AsyncMock(return_value=store_html)),
        patch(FLYER_PATH, new=AsyncMock()),
        patch(OVERVIEW_PATH, new=AsyncMock()),
    ):
        with pytest.raises(api.KauflandRegionMismatchError):
            await coordinator._async_fetch_all(AsyncMock())


async def test_price_overview_failure_keeps_flyer_offers(hass: HomeAssistant) -> None:
    """The flyer remains available when the offers overview cannot be loaded."""
    store_html, flyer_payload, _ = _load_fixtures()
    coordinator = _make_coordinator(hass)

    async def fake_fetch_flyer(session, identifier):
        if identifier == "DE_de_KDZ1_1980_D51-P":
            return flyer_payload
        raise api.KauflandFlyerNotFoundError(identifier)

    with (
        patch(NOW_PATH, return_value=FIXED_NOW),
        patch(STORE_PAGE_PATH, new=AsyncMock(return_value=store_html)),
        patch(FLYER_PATH, side_effect=fake_fetch_flyer),
        patch(
            OVERVIEW_PATH,
            new=AsyncMock(side_effect=api.KauflandConnectionError("offline")),
        ),
    ):
        data = await coordinator._async_fetch_all(AsyncMock())

    assert data["price_enrichment"] is False
    assert len(data["discounts"]) == 2
    assert data["discounts"][0]["price"] == ""


async def test_no_flyer_raises_update_failed(hass: HomeAssistant) -> None:
    """Without current flyer and without cache the update fails cleanly."""
    store_html = (
        '<html><head><title>Dein Kaufland Teststadt | Kaufland</title></head><body>'
        '<a href="https://leaflets.kaufland.com/de-DE/DE_de_KDZ1_1980_D50/ar/1980">'
        "Vorwoche</a></body></html>"
    )
    coordinator = _make_coordinator(hass)

    with (
        patch(NOW_PATH, return_value=FIXED_NOW),
        patch(STORE_PAGE_PATH, new=AsyncMock(return_value=store_html)),
        patch(
            FLYER_PATH,
            new=AsyncMock(side_effect=api.KauflandFlyerNotFoundError("weg")),
        ),
        patch(OVERVIEW_PATH, new=AsyncMock()),
    ):
        with pytest.raises(UpdateFailed, match="Kein passender Kaufland-Prospekt"):
            await coordinator._async_update_data()

    assert coordinator._backoff_until is not None


async def test_no_flyer_uses_valid_cache(hass: HomeAssistant) -> None:
    """A valid current-week cache keeps entities available when fetching fails."""
    store_html = (
        '<html><head><title>Dein Kaufland Teststadt | Kaufland</title></head><body>'
        '<a href="https://leaflets.kaufland.com/de-DE/DE_de_KDZ1_1980_D50/ar/1980">'
        "Vorwoche</a></body></html>"
    )
    cached_data = {
        "current_week": 51,
        "valid_until": "2026-12-19",
        "leaflet_url": LEAFLET_URL,
        "discounts": [{"product": "Cache-Angebot", "price": "1,00 €"}],
    }
    coordinator = _make_coordinator(hass, initial_data=cached_data)
    coordinator._last_success = FIXED_NOW - datetime.timedelta(hours=13)

    with (
        patch(NOW_PATH, return_value=FIXED_NOW),
        patch(STORE_PAGE_PATH, new=AsyncMock(return_value=store_html)),
        patch(
            FLYER_PATH,
            new=AsyncMock(side_effect=api.KauflandFlyerNotFoundError("weg")),
        ),
        patch(OVERVIEW_PATH, new=AsyncMock()),
    ):
        data = await coordinator._async_update_data()

    assert data is cached_data


async def test_cache_validity(hass: HomeAssistant) -> None:
    """Cache is reused only within the interval and for the current week."""
    coordinator = _make_coordinator(
        hass,
        initial_data={"current_week": 51, "valid_until": "2026-12-19"},
    )
    coordinator._last_success = FIXED_NOW - datetime.timedelta(hours=1)

    with patch(NOW_PATH, return_value=FIXED_NOW):
        assert coordinator._cache_is_fresh() is True

        coordinator._last_success = FIXED_NOW - datetime.timedelta(hours=13)
        assert coordinator._cache_is_fresh() is False

        coordinator._last_success = FIXED_NOW - datetime.timedelta(hours=1)
        coordinator.data = {"current_week": 50, "valid_until": "2026-12-19"}
        assert coordinator._cache_is_fresh() is False

        coordinator.data = {"current_week": 51, "valid_until": "2026-12-14"}
        assert coordinator._cache_is_fresh() is False

        coordinator.data = {"current_week": 51, "valid_until": "2026-12-19"}
        coordinator._last_success = FIXED_NOW - datetime.timedelta(hours=13)
        assert coordinator._cached_current_valid() is True
