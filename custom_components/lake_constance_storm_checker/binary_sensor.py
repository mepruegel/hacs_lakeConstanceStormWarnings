"""Binary sensors: is there a warning?"""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import DOMAIN as PLATFORM, BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import AREAS
from .coordinator import StatusCoordinator, StormCheckerConfigEntry
from .entity import StormCheckerEntity
from .status import NO_WARNING, STORM, STRONG_WIND, UNKNOWN, area_attributes, area_status, areas_with


async def async_setup_entry(
    hass: HomeAssistant,
    entry: StormCheckerConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the binary sensors."""
    coordinator = entry.runtime_data.status
    async_add_entities(
        [
            *(AreaWarning(coordinator, area) for area in AREAS),
            LakeWarning(coordinator, "storm_warning", STORM),
            LakeWarning(coordinator, "strong_wind_warning", STRONG_WIND),
        ]
    )


class AreaWarning(StormCheckerEntity[StatusCoordinator], BinarySensorEntity):
    """On while an area has any warning, unknown if the status is unknown."""

    def __init__(self, coordinator: StatusCoordinator, area: str) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, PLATFORM, f"{area}_warning")
        self._area = area

    @property
    def is_on(self) -> bool | None:
        """Return the warning state."""
        status = area_status(self.coordinator.data, self._area, dt_util.utcnow())
        return None if status == UNKNOWN else status != NO_WARNING

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the details of the warning."""
        return area_attributes(self.coordinator.data, self._area, dt_util.utcnow())


class LakeWarning(StormCheckerEntity[StatusCoordinator], BinarySensorEntity):
    """On while at least one area has exactly this warning."""

    def __init__(self, coordinator: StatusCoordinator, key: str, status: str) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, PLATFORM, key)
        self._status = status
        self._attribute = f"areas_with_{key}"

    @property
    def is_on(self) -> bool | None:
        """Return the warning state, unknown if an area without data could change it."""
        now = dt_util.utcnow()
        if areas_with(self.coordinator.data, self._status, now):
            return True
        return None if areas_with(self.coordinator.data, UNKNOWN, now) else False

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the affected areas."""
        return {
            self._attribute: areas_with(self.coordinator.data, self._status, dt_util.utcnow())
        }
