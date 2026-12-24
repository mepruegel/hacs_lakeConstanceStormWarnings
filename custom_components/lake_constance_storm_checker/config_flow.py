"""Setup dialog and options."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from yarl import URL

from homeassistant.components.weather import DOMAIN as WEATHER_DOMAIN, WeatherEntityFeature
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.const import ATTR_SUPPORTED_FEATURES
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import StormbeaconClient, StormbeaconError
from .const import CONF_STATUS_URL, CONF_WEATHER_ENTITY, DEFAULT_STATUS_URL, DOMAIN

WEATHER_FIELD = {
    vol.Optional(CONF_WEATHER_ENTITY): selector.EntitySelector(
        selector.EntitySelectorConfig(domain=WEATHER_DOMAIN)
    )
}
URL_FIELD = {
    vol.Optional(CONF_STATUS_URL): selector.TextSelector(
        selector.TextSelectorConfig(type=selector.TextSelectorType.URL)
    )
}


def _valid_url(value: str) -> bool:
    try:
        url = URL(value)
    except ValueError:
        return False
    return url.scheme in ("http", "https") and bool(url.host)


async def _validate(hass: HomeAssistant, user_input: dict[str, Any]) -> dict[str, str]:
    """Return errors by field."""
    if weather := user_input.get(CONF_WEATHER_ENTITY):
        state = hass.states.get(weather)
        features = state.attributes.get(ATTR_SUPPORTED_FEATURES) if state else None
        if features is not None and not features & WeatherEntityFeature.FORECAST_DAILY:
            return {CONF_WEATHER_ENTITY: "no_daily_forecast"}
    url = user_input.get(CONF_STATUS_URL)
    if url and not _valid_url(url):
        return {CONF_STATUS_URL: "invalid_url"}
    try:
        await StormbeaconClient(async_get_clientsession(hass), url or DEFAULT_STATUS_URL).async_get()
    except StormbeaconError:
        return {"base": "cannot_connect"}
    return {}


class StormCheckerConfigFlow(ConfigFlow, domain=DOMAIN):
    """One optional question: which weather entity provides the forecast?"""

    VERSION = 6

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> StormCheckerOptionsFlow:
        """Return the options flow."""
        return StormCheckerOptionsFlow()

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Handle the dialog."""
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = await _validate(self.hass, user_input)
            if not errors:
                return self.async_create_entry(
                    title="Lake Constance Storm Checker", data={}, options=user_input
                )
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(vol.Schema(WEATHER_FIELD), user_input),
            errors=errors,
        )


class StormCheckerOptionsFlow(OptionsFlowWithReload):
    """Change the weather entity or use another address."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Handle the options."""
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = await _validate(self.hass, user_input)
            if not errors:
                return self.async_create_entry(data=user_input)
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema(WEATHER_FIELD | URL_FIELD),
                self.config_entry.options if user_input is None else user_input,
            ),
            errors=errors,
        )
