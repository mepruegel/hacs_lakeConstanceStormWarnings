"""Warning states derived from the status document."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from .api import StormbeaconData
from .const import AREAS

NO_WARNING = "noWarning"
STRONG_WIND = "StrongWindWarning"
STORM = "StormWarning"
UNKNOWN = "UnknownStatus"

# State names of the first release. Automations depend on them.
_STATES = {"none": NO_WARNING, "strongwind": STRONG_WIND, "storm": STORM}
_DETAILS = ("event", "severity", "gusts", "wind_direction", "since")


def area_status(data: StormbeaconData, area: str, now: datetime) -> str:
    """Return the warning state of an area, UNKNOWN if the document is stale."""
    if data.is_stale(now):
        return UNKNOWN
    level = data.areas.get(area, {}).get("level")
    return _STATES.get(level, UNKNOWN) if isinstance(level, str) else UNKNOWN


def area_attributes(data: StormbeaconData, area: str, now: datetime) -> dict[str, Any]:
    """Return the state and, during a warning, its details."""
    status = area_status(data, area, now)
    attributes: dict[str, Any] = {"status": status}
    if status in (STRONG_WIND, STORM):
        attributes |= {k: v for k, v in data.areas[area].items() if k in _DETAILS}
    return attributes


def areas_with(data: StormbeaconData, status: str, now: datetime) -> list[str]:
    """Return the areas that have this state."""
    return [area for area in AREAS if area_status(data, area, now) == status]
