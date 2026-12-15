"""Tests for the Kaufland-Angebote-Regional config and options flow."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.kaufland_angebote_regional import api
from custom_components.kaufland_angebote_regional.const import (
    CONF_PRODUCT_FILTERS,
    CONF_REGION_CODE,
    CONF_STORE_NUMBER,
    CONF_UPDATE_INTERVAL,
    DOMAIN,
)

VALIDATE_PATH = "custom_components.kaufland_angebote_regional.config_flow.api.async_validate_store"


@pytest.fixture(autouse=True)
def mock_setup_entry():
    """Do not set up the integration when a config entry is created."""
    with patch(
        "custom_components.kaufland_angebote_regional.async_setup_entry",
        return_value=True,
    ):
        yield


async def _start_user_flow(hass: HomeAssistant) -> dict:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] == "form"
    assert result["step_id"] == "user"
    return result


async def test_user_flow_creates_entry(hass: HomeAssistant) -> None:
    """A valid region and store number create the config entry."""
    with patch(VALIDATE_PATH, new_callable=AsyncMock) as validate:
        result = await _start_user_flow(hass)
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {CONF_REGION_CODE: "KDZ1", CONF_STORE_NUMBER: "1980"},
        )

    assert result["type"] == "create_entry"
    assert result["title"] == "Kaufland 1980 (KDZ1)"
    assert result["data"] == {
        CONF_REGION_CODE: "KDZ1",
        CONF_STORE_NUMBER: "1980",
    }
    validate.assert_awaited_once()
    args = validate.await_args.args
    assert args[1:3] == ("KDZ1", "1980")
    assert args[3] == api.leaflet_week_for_date(dt_util.now().date())


async def test_user_flow_pads_short_store_number(hass: HomeAssistant) -> None:
    """Short store numbers are padded to four digits."""
    with patch(VALIDATE_PATH, new_callable=AsyncMock) as validate:
        result = await _start_user_flow(hass)
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {CONF_REGION_CODE: "KDZ1", CONF_STORE_NUMBER: "300"},
        )

    assert result["type"] == "create_entry"
    assert result["data"][CONF_STORE_NUMBER] == "0300"
    assert validate.await_args.args[2] == "0300"


async def test_user_flow_invalid_region(hass: HomeAssistant) -> None:
    """Invalid regional codes show a field error without a network call."""
    with patch(VALIDATE_PATH, new_callable=AsyncMock) as validate:
        result = await _start_user_flow(hass)
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {CONF_REGION_CODE: "!", CONF_STORE_NUMBER: "1980"},
        )

    assert result["type"] == "form"
    assert result["errors"] == {CONF_REGION_CODE: "invalid_region"}
    validate.assert_not_awaited()


async def test_user_flow_invalid_store(hass: HomeAssistant) -> None:
    """Non-numeric store numbers show a field error."""
    with patch(VALIDATE_PATH, new_callable=AsyncMock) as validate:
        result = await _start_user_flow(hass)
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {CONF_REGION_CODE: "KDZ1", CONF_STORE_NUMBER: "12ab"},
        )

    assert result["type"] == "form"
    assert result["errors"] == {CONF_STORE_NUMBER: "invalid_store"}
    validate.assert_not_awaited()


@pytest.mark.parametrize(
    ("exception", "field", "error"),
    [
        (api.KauflandStoreNotFoundError("weg"), "base", "store_not_found"),
        (
            api.KauflandRegionMismatchError("falsch"),
            CONF_REGION_CODE,
            "region_mismatch",
        ),
        (
            api.KauflandFlyerNotFoundError("leer"),
            "base",
            "no_current_flyer",
        ),
        (
            api.KauflandAccessBlockedError("403"),
            "base",
            "cannot_connect",
        ),
        (
            api.KauflandConnectionError("offline"),
            "base",
            "cannot_connect",
        ),
        (api.KauflandError("kaputt"), "base", "unknown"),
    ],
)
async def test_user_flow_validation_errors(
    hass: HomeAssistant,
    exception: Exception,
    field: str,
    error: str,
) -> None:
    """Validation exceptions are shown as form errors."""
    with patch(VALIDATE_PATH, new_callable=AsyncMock, side_effect=exception):
        result = await _start_user_flow(hass)
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {CONF_REGION_CODE: "KDZ1", CONF_STORE_NUMBER: "1980"},
        )

    assert result["type"] == "form"
    assert result["errors"] == {field: error}


async def test_user_flow_already_configured(hass: HomeAssistant) -> None:
    """The same region and store cannot be configured twice."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Kaufland 1980 (KDZ1)",
        data={CONF_REGION_CODE: "KDZ1", CONF_STORE_NUMBER: "1980"},
        unique_id=f"{DOMAIN}_kdz1_1980",
    )
    entry.add_to_hass(hass)

    with patch(VALIDATE_PATH, new_callable=AsyncMock) as validate:
        result = await _start_user_flow(hass)
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {CONF_REGION_CODE: "kdz1", CONF_STORE_NUMBER: "1980"},
        )

    assert result["type"] == "abort"
    assert result["reason"] == "already_configured"
    validate.assert_not_awaited()


async def test_options_flow(hass: HomeAssistant) -> None:
    """Options flow saves update interval and cleaned product filters."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Kaufland 1980 (KDZ1)",
        data={CONF_REGION_CODE: "KDZ1", CONF_STORE_NUMBER: "1980"},
        options={CONF_UPDATE_INTERVAL: 12, CONF_PRODUCT_FILTERS: ["Butter"]},
        unique_id=f"{DOMAIN}_kdz1_1980",
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] == "form"
    assert result["step_id"] == "init"

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_UPDATE_INTERVAL: 6,
            CONF_PRODUCT_FILTERS: [" Butter ", "Kaffee", "  ", "Kaffee"],
        },
    )

    assert result["type"] == "create_entry"
    assert result["data"] == {
        CONF_UPDATE_INTERVAL: 6,
        CONF_PRODUCT_FILTERS: ["Butter", "Kaffee"],
    }
