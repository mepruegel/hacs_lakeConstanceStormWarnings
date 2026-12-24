"""The forecast text for the display."""

from __future__ import annotations

from datetime import datetime

from homeassistant.components.weather import WeatherEntityFeature
from homeassistant.core import SupportsResponse
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.lake_constance_storm_checker.const import CONF_WEATHER_ENTITY, DOMAIN
from custom_components.lake_constance_storm_checker.forecast import build_forecast

from .conftest import NOW

METRIC = {"temperature_unit": "°C", "wind_speed_unit": "km/h", "precipitation_unit": "mm"}
SENSOR = "sensor.lake_constance_forecast"


def day(date, **values):
    base = {
        "datetime": f"{date}T11:00:00+00:00", "condition": "rainy", "temperature": 8.4,
        "templow": 2.6, "wind_speed": 35.0, "wind_bearing": 265, "precipitation": 21.7,
    }
    return base | values


@pytest.fixture(autouse=True)
async def _berlin(hass):
    await hass.config.async_set_time_zone("Europe/Berlin")


@pytest.fixture
def now():
    return datetime(2026, 12, 24, 1, 45, tzinfo=dt_util.get_time_zone("Europe/Berlin"))


def test_format_and_past_days(now):
    days = [
        day("2026-12-23"),
        day("2026-12-24"),
        day("2026-12-25", condition="cloudy", temperature=-0.4, templow=-6.5, precipitation=0.4),
        day("2026-12-26", wind_bearing=359, wind_speed=0.5),
        day("2026-12-27", wind_bearing="SSW", precipitation=None),
        day("2026-12-28"),
    ]
    assert build_forecast(days, METRIC, now) == (
        "HEUTE,rainy,8,3,W 5 Bft · 22 mm|"
        "FREITAG,cloudy,0,-6,W 5 Bft|"
        "SAMSTAG,rainy,8,3,N 0 Bft · 22 mm|"
        "SONNTAG,rainy,8,3,SW 5 Bft"
    )


def test_day_is_local_not_utc(now):
    # 23:00 UTC on the 23rd is midnight of the 24th in Berlin
    assert build_forecast([day("", datetime="2026-12-23T23:00:00+00:00")], METRIC, now).startswith("HEUTE,")


def test_units_are_converted(now):
    imperial = {"temperature_unit": "°F", "wind_speed_unit": "mph", "precipitation_unit": "in"}
    days = [day("2026-12-24", temperature=50, templow=32, wind_speed=21.7, precipitation=1)]
    assert build_forecast(days, imperial, now) == "HEUTE,rainy,10,0,W 5 Bft · 25 mm"


def test_missing_values(now):
    days = [
        day("2026-12-24", templow=None, wind_speed=None, precipitation=None, condition=None),
        day("2026-12-25", temperature=None),
        day("2026-12-26", wind_bearing=None),
        {"datetime": "nonsense"},
    ]
    assert build_forecast(days, METRIC, now) == "HEUTE,cloudy,8,8,–|SAMSTAG,rainy,8,3,5 Bft · 22 mm"
    assert build_forecast([], METRIC, now) is None


def test_longest_text_fits_a_state(now):
    days = [
        day(f"2026-12-{d}", condition="lightning-rainy", temperature=-10, templow=-20,
            wind_speed=130, wind_bearing=225, precipitation=1234)
        for d in range(24, 28)
    ]
    assert len(build_forecast(days, METRIC, now)) <= 255


def _weather(hass, days):
    async def get_forecasts(call):
        assert call.data["type"] == "daily"
        return {call.data["entity_id"][0]: {"forecast": days}}

    hass.services.async_register(
        "weather", "get_forecasts", get_forecasts, supports_response=SupportsResponse.ONLY
    )
    hass.states.async_set(
        "weather.bodensee", "rainy",
        METRIC | {"supported_features": WeatherEntityFeature.FORECAST_DAILY},
    )


async def _setup(hass):
    entry = MockConfigEntry(
        domain=DOMAIN, version=6, options={CONF_WEATHER_ENTITY: "weather.bodensee"}
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


@pytest.mark.freeze_time(NOW)
async def test_sensor(hass, mock_status):
    _weather(hass, [day("2026-12-24")])
    await _setup(hass)
    assert hass.states.get(SENSOR).state == "HEUTE,rainy,8,3,W 5 Bft · 22 mm"


@pytest.mark.freeze_time(NOW)
async def test_weather_entity_appears_later(hass, mock_status):
    await _setup(hass)
    assert hass.states.get(SENSOR).state == "unavailable"
    assert hass.states.get("sensor.lake_constance_west_status").state == "StormWarning"
    _weather(hass, [day("2026-12-24")])
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get(SENSOR).state.startswith("HEUTE,")
