"""Reads single measurements from the status document. Anything unusable becomes None."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from .api import StormbeaconData, parse_time

_HISTORY_DAYS = 30
_TREND_MAX_AGE = timedelta(hours=48)


def number(source: dict[str, Any], key: str) -> int | float | None:
    """Return a numeric field."""
    value = source.get(key)
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def _dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def wind(data: StormbeaconData, area: str) -> dict[str, Any]:
    """Return the wind measurement of an area."""
    return _dict(data.areas.get(area, {}).get("wind"))


def visibility(data: StormbeaconData) -> dict[str, Any]:
    """Return the visibility measurement."""
    return _dict(data.measurements.get("visibility"))


def water_level(data: StormbeaconData) -> dict[str, Any]:
    """Return the water level measurement."""
    return _dict(data.measurements.get("water_level"))


def water_temperature(data: StormbeaconData) -> dict[str, Any]:
    """Return the water temperature of the first station."""
    stations = data.measurements.get("water_temperature")
    return _dict(stations[0]) if isinstance(stations, list) and stations else {}


def history(data: StormbeaconData) -> list[dict[str, Any]]:
    """Return the usable midnight values of the water level, oldest first."""
    entries = water_level(data).get("history_30d")
    if not isinstance(entries, list):
        return []
    usable = [
        e for e in entries
        if isinstance(e, dict) and number(e, "cm") is not None and parse_time(e.get("at"))
    ]
    return usable[-_HISTORY_DAYS:]


def history_text(data: StormbeaconData) -> str | None:
    """Return the history as "cm:275,274,...".

    The prefix keeps Home Assistant templates from turning the text into a list.
    """
    values = [str(round(e["cm"])) for e in history(data)]
    return "cm:" + ",".join(values) if values else None


def trend_reference(data: StormbeaconData) -> dict[str, Any] | None:
    """Return the latest midnight value, unless it is too old to compare with."""
    entries = history(data)
    measured_at = parse_time(water_level(data).get("measured_at"))
    if not entries or measured_at is None:
        return None
    if measured_at - parse_time(entries[-1]["at"]) > _TREND_MAX_AGE:
        return None
    return entries[-1]


def trend(data: StormbeaconData) -> int | None:
    """Return the change of the water level since the reference in cm."""
    current = number(water_level(data), "cm")
    reference = trend_reference(data)
    if current is None or reference is None:
        return None
    return round(current - reference["cm"])
