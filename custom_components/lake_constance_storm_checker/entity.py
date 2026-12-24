"""Common base of all entities."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity, DataUpdateCoordinator

from .const import ATTRIBUTION, DOMAIN


class StormCheckerEntity[CoordinatorT: DataUpdateCoordinator](CoordinatorEntity[CoordinatorT]):
    """Entity with a fixed id: displays and automations rely on it."""

    _attr_attribution = ATTRIBUTION
    _attr_has_entity_name = True

    def __init__(self, coordinator: CoordinatorT, platform: str, key: str) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{DOMAIN}_{key}"
        self._attr_translation_key = key
        # Suggested id, independent of the language. A rename by the user wins.
        self.entity_id = f"{platform}.lake_constance_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, "lake_constance")},
            name="Lake Constance",
            manufacturer="Stormbeacon",
            entry_type=DeviceEntryType.SERVICE,
        )
