"""Setup dialog, options and diagnostics."""

from __future__ import annotations

from homeassistant.components.weather import WeatherEntityFeature
from homeassistant.config_entries import SOURCE_USER
from homeassistant.data_entry_flow import FlowResultType
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.lake_constance_storm_checker.const import (
    CONF_STATUS_URL,
    CONF_WEATHER_ENTITY,
    DEFAULT_STATUS_URL,
    DOMAIN,
)
from custom_components.lake_constance_storm_checker.diagnostics import (
    async_get_config_entry_diagnostics,
)

from .conftest import NOW

CUSTOM = "https://example.test/status.json?sig=SECRET"


@pytest.fixture(autouse=True)
def _weather_states(hass):
    hass.states.async_set(
        "weather.daily", "sunny", {"supported_features": WeatherEntityFeature.FORECAST_DAILY}
    )
    hass.states.async_set(
        "weather.hourly", "sunny", {"supported_features": WeatherEntityFeature.FORECAST_HOURLY}
    )


async def _start(hass):
    return await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})


async def test_without_any_input(hass, mock_status):
    form = await _start(hass)
    assert form["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(form["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert (result["data"], result["options"], result["version"]) == ({}, {}, 6)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.lake_constance_forecast") is None


async def test_errors_then_success(hass, aioclient_mock, doc):
    aioclient_mock.get(DEFAULT_STATUS_URL, status=500)
    form = await _start(hass)
    result = await hass.config_entries.flow.async_configure(
        form["flow_id"], {CONF_WEATHER_ENTITY: "weather.hourly"}
    )
    assert result["errors"] == {CONF_WEATHER_ENTITY: "no_daily_forecast"}
    result = await hass.config_entries.flow.async_configure(
        form["flow_id"], {CONF_WEATHER_ENTITY: "weather.daily"}
    )
    assert result["errors"] == {"base": "cannot_connect"}
    aioclient_mock.clear_requests()
    aioclient_mock.get(DEFAULT_STATUS_URL, json=doc)
    result = await hass.config_entries.flow.async_configure(
        form["flow_id"], {CONF_WEATHER_ENTITY: "weather.daily"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["options"] == {CONF_WEATHER_ENTITY: "weather.daily"}


async def test_only_one_entry(hass, mock_status):
    MockConfigEntry(domain=DOMAIN, version=6).add_to_hass(hass)
    result = await _start(hass)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "single_instance_allowed"


async def test_options_can_be_set_and_cleared(hass, mock_status, doc):
    entry = MockConfigEntry(domain=DOMAIN, version=6)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)

    form = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        form["flow_id"], {CONF_STATUS_URL: "ftp://nope"}
    )
    assert result["errors"] == {CONF_STATUS_URL: "invalid_url"}
    mock_status.get(CUSTOM, json=doc)
    result = await hass.config_entries.options.async_configure(
        form["flow_id"], {CONF_WEATHER_ENTITY: "weather.daily", CONF_STATUS_URL: CUSTOM}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options == {CONF_WEATHER_ENTITY: "weather.daily", CONF_STATUS_URL: CUSTOM}
    assert hass.states.get("sensor.lake_constance_forecast") is not None

    form = await hass.config_entries.options.async_init(entry.entry_id)
    await hass.config_entries.options.async_configure(form["flow_id"], {})
    await hass.async_block_till_done()
    assert entry.options == {}
    assert hass.states.get("sensor.lake_constance_forecast") is None


@pytest.mark.freeze_time(NOW)
async def test_diagnostics_hide_the_token(hass, aioclient_mock, doc):
    aioclient_mock.get(CUSTOM, json=doc)
    entry = MockConfigEntry(domain=DOMAIN, version=6, options={CONF_STATUS_URL: CUSTOM})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    result = await async_get_config_entry_diagnostics(hass, entry)
    assert "SECRET" not in str(result)
    assert result["status"]["areas"]["west"]["level"] == "storm"
