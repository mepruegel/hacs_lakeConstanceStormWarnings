"""Sensors: warning state, measurements and forecast."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    DOMAIN as PLATFORM,
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import DEGREE, UnitOfLength, UnitOfSpeed, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.typing import StateType
from homeassistant.util import dt as dt_util

from . import measurements as meas
from .api import StormbeaconData
from .const import AREAS, DOMAIN
from .coordinator import StatusCoordinator, StormCheckerConfigEntry
from .entity import StormCheckerEntity
from .forecast import ForecastCoordinator
from .status import area_attributes, area_status

FORECAST_KEY = "forecast"


@dataclass(frozen=True, kw_only=True)
class MeasurementDescription(SensorEntityDescription):
    """Describes where a measurement comes from."""

    source_fn: Callable[[StormbeaconData], dict[str, Any]]
    value_fn: Callable[[StormbeaconData], StateType]


def _wind(area: str, key: str, field: str, **kwargs: Any) -> MeasurementDescription:
    return MeasurementDescription(
        key=f"{area}_{key}",
        source_fn=lambda data: meas.wind(data, area),
        value_fn=lambda data: meas.number(meas.wind(data, area), field),
        **kwargs,
    )


def _wind_descriptions(area: str) -> tuple[MeasurementDescription, ...]:
    speed: dict[str, Any] = {
        "device_class": SensorDeviceClass.WIND_SPEED,
        "native_unit_of_measurement": UnitOfSpeed.KILOMETERS_PER_HOUR,
        "state_class": SensorStateClass.MEASUREMENT,
    }
    return (
        _wind(area, "wind_speed", "speed_kmh", **speed),
        _wind(area, "wind_gust", "gust_kmh", **speed),
        _wind(
            area, "wind_beaufort", "beaufort",
            native_unit_of_measurement="Bft", state_class=SensorStateClass.MEASUREMENT,
        ),
        _wind(
            area, "wind_direction", "direction_deg",
            device_class=SensorDeviceClass.WIND_DIRECTION,
            native_unit_of_measurement=DEGREE,
            state_class=SensorStateClass.MEASUREMENT_ANGLE,
        ),
    )


MEASUREMENTS: tuple[MeasurementDescription, ...] = (
    *(description for area in AREAS for description in _wind_descriptions(area)),
    MeasurementDescription(
        key="water_level",
        device_class=SensorDeviceClass.DISTANCE,
        native_unit_of_measurement=UnitOfLength.CENTIMETERS,
        state_class=SensorStateClass.MEASUREMENT,
        source_fn=meas.water_level,
        value_fn=lambda data: meas.number(meas.water_level(data), "cm"),
    ),
    MeasurementDescription(
        key="water_level_trend",
        native_unit_of_measurement=UnitOfLength.CENTIMETERS,
        state_class=SensorStateClass.MEASUREMENT,
        source_fn=lambda data: meas.water_level(data)
        | {"reference_at": (meas.trend_reference(data) or {}).get("at")},
        value_fn=meas.trend,
    ),
    MeasurementDescription(
        key="water_level_history",
        source_fn=meas.water_level,
        value_fn=meas.history_text,
    ),
    MeasurementDescription(
        key="water_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        source_fn=meas.water_temperature,
        value_fn=lambda data: meas.number(meas.water_temperature(data), "celsius"),
    ),
    MeasurementDescription(
        key="visibility",
        device_class=SensorDeviceClass.DISTANCE,
        native_unit_of_measurement=UnitOfLength.KILOMETERS,
        state_class=SensorStateClass.MEASUREMENT,
        source_fn=meas.visibility,
        value_fn=lambda data: meas.number(meas.visibility(data), "km"),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: StormCheckerConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensors."""
    status = entry.runtime_data.status
    entities: list[SensorEntity] = [
        *(AreaStatus(status, area) for area in AREAS),
        LastUpdate(status),
        *(Measurement(status, description) for description in MEASUREMENTS),
    ]
    if (forecast := entry.runtime_data.forecast) is not None:
        entities.append(Forecast(forecast))
    else:
        registry = er.async_get(hass)
        if old := registry.async_get_entity_id(PLATFORM, DOMAIN, f"{DOMAIN}_{FORECAST_KEY}"):
            registry.async_remove(old)
    async_add_entities(entities)


class AreaStatus(StormCheckerEntity[StatusCoordinator], SensorEntity):
    """Warning state of an area."""

    def __init__(self, coordinator: StatusCoordinator, area: str) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, PLATFORM, f"{area}_status")
        self._area = area

    @property
    def native_value(self) -> str:
        """Return the state."""
        return area_status(self.coordinator.data, self._area, dt_util.utcnow())

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the details of the warning."""
        return area_attributes(self.coordinator.data, self._area, dt_util.utcnow())


class LastUpdate(StormCheckerEntity[StatusCoordinator], SensorEntity):
    """When Stormbeacon last checked the warnings."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, coordinator: StatusCoordinator) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, PLATFORM, "last_update")

    @property
    def native_value(self) -> datetime | None:
        """Return the time."""
        return self.coordinator.data.checked_at


class Measurement(StormCheckerEntity[StatusCoordinator], SensorEntity):
    """A measured value. Unavailable without a current value."""

    entity_description: MeasurementDescription

    def __init__(
        self, coordinator: StatusCoordinator, description: MeasurementDescription
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, PLATFORM, description.key)
        self.entity_description = description

    @property
    def available(self) -> bool:
        """Return True if there is a current value."""
        return super().available and self.native_value is not None

    @property
    def native_value(self) -> StateType:
        """Return the value."""
        if self.coordinator.data.is_stale(dt_util.utcnow()):
            return None
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return where and when it was measured."""
        source = self.entity_description.source_fn(self.coordinator.data)
        return {k: source[k] for k in ("station", "measured_at", "reference_at") if source.get(k)}


class Forecast(StormCheckerEntity[ForecastCoordinator], SensorEntity):
    """Four days of forecast as text for a display."""

    def __init__(self, coordinator: ForecastCoordinator) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, PLATFORM, FORECAST_KEY)
        self._attr_attribution = None  # belongs to the weather entity, not to Stormbeacon

    @property
    def available(self) -> bool:
        """Return True if there is a forecast."""
        return super().available and self.coordinator.data is not None

    @property
    def native_value(self) -> str | None:
        """Return the text."""
        return self.coordinator.data
