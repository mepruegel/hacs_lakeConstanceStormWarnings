"""The Lake Constance Storm Checker integration."""

from __future__ import annotations

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .const import CONF_WEATHER_ENTITY, LOGGER
from .coordinator import RuntimeData, StatusCoordinator, StormCheckerConfigEntry
from .forecast import ForecastCoordinator

PLATFORMS: list[Platform] = [Platform.BINARY_SENSOR, Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: StormCheckerConfigEntry) -> bool:
    """Set up the integration from a config entry."""
    status = StatusCoordinator(hass, entry)
    await status.async_config_entry_first_refresh()

    forecast = None
    if weather_entity := entry.options.get(CONF_WEATHER_ENTITY):
        forecast = ForecastCoordinator(hass, entry, weather_entity)
        # Not a first refresh: warnings must work even if the weather entity does not.
        await forecast.async_refresh()
        entry.async_on_unload(forecast.async_follow_weather_entity())

    entry.runtime_data = RuntimeData(status=status, forecast=forecast)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: StormCheckerConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_migrate_entry(hass: HomeAssistant, entry: StormCheckerConfigEntry) -> bool:
    """Migrate entries of the old API (up to 0.0.7) to Stormbeacon."""
    if entry.version > 6:
        return False
    # The old address and key are useless for Stormbeacon. Entities keep their unique ids.
    hass.config_entries.async_update_entry(entry, data={}, options={}, version=6)
    LOGGER.info("Migrated to Stormbeacon, address and API code are no longer needed")
    return True
