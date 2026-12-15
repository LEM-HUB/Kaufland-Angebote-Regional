"""Config flow for the Kaufland-Angebote-Regional integration."""

from __future__ import annotations

import logging
import re
from typing import Any, cast

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    selector,
)
from homeassistant.util import dt as dt_util

from . import api
from .const import (
    CONF_PRODUCT_FILTERS,
    CONF_REGION_CODE,
    CONF_STORE_NUMBER,
    CONF_UPDATE_INTERVAL,
    DEFAULT_UPDATE_INTERVAL,
    DOMAIN,
    MAX_UPDATE_INTERVAL,
    MIN_UPDATE_INTERVAL,
)

_LOGGER = logging.getLogger(__name__)

_REGION_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{1,19}$")
_STORE_RE = re.compile(r"^\d{1,6}$")


def _normalize_store_number(value: Any) -> str:
    """Normalize a store number to at least four digits."""
    store = str(value).strip()
    if len(store) < 4:
        store = store.zfill(4)
    return store


class KauflandConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Kaufland-Angebote-Regional."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Ask for regional code and store number and validate both."""
        errors: dict[str, str] = {}

        if user_input is not None:
            region = str(user_input.get(CONF_REGION_CODE, "")).strip()
            store = _normalize_store_number(user_input.get(CONF_STORE_NUMBER, ""))

            if not _REGION_RE.fullmatch(region):
                errors[CONF_REGION_CODE] = "invalid_region"
            elif not _STORE_RE.fullmatch(store):
                errors[CONF_STORE_NUMBER] = "invalid_store"
            else:
                await self.async_set_unique_id(
                    f"{DOMAIN}_{region.casefold()}_{store}"
                )
                self._abort_if_unique_id_configured()

                try:
                    session = async_get_clientsession(self.hass)
                    week = api.leaflet_week_for_date(dt_util.now().date())
                    await api.async_validate_store(session, region, store, week)
                except api.KauflandStoreNotFoundError:
                    errors["base"] = "store_not_found"
                except api.KauflandRegionMismatchError:
                    errors[CONF_REGION_CODE] = "region_mismatch"
                except api.KauflandFlyerNotFoundError:
                    errors["base"] = "no_current_flyer"
                except (
                    api.KauflandAccessBlockedError,
                    api.KauflandConnectionError,
                ):
                    errors["base"] = "cannot_connect"
                except api.KauflandError:
                    _LOGGER.exception("Unexpected Kaufland error during config flow")
                    errors["base"] = "unknown"
                else:
                    return self.async_create_entry(
                        title=f"Kaufland {store} ({region})",
                        data={
                            CONF_REGION_CODE: region,
                            CONF_STORE_NUMBER: store,
                        },
                    )

        schema = vol.Schema(
            {
                vol.Required(CONF_REGION_CODE): selector({"text": {}}),
                vol.Required(CONF_STORE_NUMBER): selector({"text": {}}),
            }
        )

        return self.async_show_form(
            step_id="user",
            data_schema=cast(Any, schema),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> KauflandOptionsFlowHandler:
        """Return the options flow handler."""
        return KauflandOptionsFlowHandler(config_entry)


class KauflandOptionsFlowHandler(config_entries.OptionsFlow):
    """Handle options for the Kaufland-Angebote-Regional integration."""

    def __init__(
        self, config_entry: config_entries.ConfigEntry | None = None
    ) -> None:
        """Initialize the options flow."""
        super().__init__()
        self._config_entry = config_entry

    @property
    def _options_entry(self) -> config_entries.ConfigEntry:
        """Return the config entry on old and new Home Assistant versions."""
        entry = getattr(self, "config_entry", None)
        if entry is not None:
            return entry
        assert self._config_entry is not None
        return self._config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Manage update interval and product filters."""
        if user_input is not None:
            cleaned = dict(user_input)
            cleaned[CONF_PRODUCT_FILTERS] = list(
                dict.fromkeys(
                    str(item).strip()
                    for item in user_input.get(CONF_PRODUCT_FILTERS, [])
                    if str(item).strip()
                )
            )
            return self.async_create_entry(title="", data=cleaned)

        current_interval = self._options_entry.options.get(
            CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL
        )
        current_filters = self._options_entry.options.get(CONF_PRODUCT_FILTERS, [])

        options_schema = vol.Schema(
            {
                vol.Optional(CONF_UPDATE_INTERVAL, default=current_interval): vol.All(
                    vol.Coerce(int),
                    vol.Range(min=MIN_UPDATE_INTERVAL, max=MAX_UPDATE_INTERVAL),
                ),
                vol.Optional(
                    CONF_PRODUCT_FILTERS,
                    default=current_filters,
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=list(current_filters),
                        multiple=True,
                        custom_value=True,
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                ),
            }
        )

        return self.async_show_form(
            step_id="init", data_schema=cast(Any, options_schema)
        )
