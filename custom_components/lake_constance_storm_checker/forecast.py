"""Turns the daily forecast of a weather entity into a short text for a display."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date, datetime
from typing import Any

from homeassistant.const import (
    STATE_UNAVAILABLE,
    UnitOfLength,
    UnitOfSpeed,
    UnitOfTemperature,
)
from homeassistant.core import CALLBACK_TYPE, Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import (
    DistanceConverter,
    SpeedConverter,
    TemperatureConverter,
)

from .const import DOMAIN, FORECAST_INTERVAL, LOGGER

MAX_DAYS = 4
_WEEKDAYS = ("MONTAG", "DIENSTAG", "MITTWOCH", "DONNERSTAG", "FREITAG", "SAMSTAG", "SONNTAG")
_DIRECTIONS = ("N", "NO", "O", "SO", "S", "SW", "W", "NW")
_CARDINALS = ("N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
              "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW")  # fmt: skip
# Lower limits of Beaufort 1 to 12 in m/s
_BEAUFORT = (0.3, 1.6, 3.4, 5.5, 8.0, 10.8, 13.9, 17.2, 20.8, 24.5, 28.5, 32.7)


def _number(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _local_date(value: Any, now: datetime) -> date | None:
    if not isinstance(value, str) or (parsed := dt_util.parse_datetime(value)) is None:
        return None
    return parsed.date() if parsed.tzinfo is None else parsed.astimezone(now.tzinfo).date()


def _direction(bearing: Any) -> str | None:
    if isinstance(bearing, str) and bearing.upper() in _CARDINALS:
        degrees: float | None = _CARDINALS.index(bearing.upper()) * 22.5
    else:
        degrees = _number(bearing)
    return None if degrees is None else _DIRECTIONS[int((degrees % 360 + 22.5) // 45) % 8]


def _detail(day: Mapping[str, Any], units: Mapping[str, Any]) -> str:
    parts = []
    if (speed := _number(day.get("wind_speed"))) is not None:
        ms = SpeedConverter.convert(
            speed,
            units.get("wind_speed_unit") or UnitOfSpeed.KILOMETERS_PER_HOUR,
            UnitOfSpeed.METERS_PER_SECOND,
        )
        beaufort = sum(ms >= limit for limit in _BEAUFORT)
        parts.append(" ".join(filter(None, (_direction(day.get("wind_bearing")), f"{beaufort} Bft"))))
    if (rain := _number(day.get("precipitation"))) is not None:
        mm = DistanceConverter.convert(
            rain,
            units.get("precipitation_unit") or UnitOfLength.MILLIMETERS,
            UnitOfLength.MILLIMETERS,
        )
        if mm >= 1:
            parts.append(f"{round(mm)} mm")
    return " · ".join(parts) or "–"


def build_forecast(
    days: list[dict[str, Any]], units: Mapping[str, Any], now: datetime
) -> str | None:
    """Return "Name,Icon,High,Low,Detail" for up to four days, separated by "|".

    `units` are the attributes of the weather entity, `now` is local time.
    """
    unit = units.get("temperature_unit") or UnitOfTemperature.CELSIUS
    result: list[str] = []
    for day in days:
        when = _local_date(day.get("datetime"), now)
        high = _number(day.get("temperature"))
        if when is None or when < now.date() or high is None:
            continue
        low = _number(day.get("templow"))
        temperatures = [
            str(round(TemperatureConverter.convert(value, unit, UnitOfTemperature.CELSIUS)))
            for value in (high, high if low is None else low)
        ]
        name = "HEUTE" if when == now.date() else _WEEKDAYS[when.weekday()]
        condition = day.get("condition") or "cloudy"
        result.append(",".join((name, condition, *temperatures, _detail(day, units))))
        if len(result) == MAX_DAYS:
            break
    return "|".join(result) or None


class ForecastCoordinator(DataUpdateCoordinator[str | None]):
    """Asks the weather entity for its daily forecast."""

    def __init__(self, hass: HomeAssistant, entry: Any, weather_entity: str) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} forecast",
            update_interval=FORECAST_INTERVAL,
        )
        self._weather_entity = weather_entity

    @callback
    def async_follow_weather_entity(self) -> CALLBACK_TYPE:
        """Refresh when the weather entity changes, e.g. when it starts after us."""

        async def changed(event: Event[EventStateChangedData]) -> None:
            await self.async_request_refresh()

        return async_track_state_change_event(self.hass, self._weather_entity, changed)

    async def _async_update_data(self) -> str | None:
        state = self.hass.states.get(self._weather_entity)
        if state is None or state.state == STATE_UNAVAILABLE:
            return None  # normal while Home Assistant starts
        try:
            response = await self.hass.services.async_call(
                "weather",
                "get_forecasts",
                {"entity_id": [self._weather_entity], "type": "daily"},
                blocking=True,
                return_response=True,
            )
        except HomeAssistantError as err:
            raise UpdateFailed(f"no forecast from {self._weather_entity}: {err}") from err
        forecast = ((response or {}).get(self._weather_entity) or {}).get("forecast") or []
        return build_forecast(forecast, state.attributes, dt_util.now())
