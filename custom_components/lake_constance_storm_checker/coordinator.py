"""Coordinator for the Stormbeacon status."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import StormbeaconClient, StormbeaconData, StormbeaconError
from .const import CONF_STATUS_URL, DEFAULT_STATUS_URL, DOMAIN, LOGGER, STATUS_INTERVAL

if TYPE_CHECKING:
    from .forecast import ForecastCoordinator


@dataclass
class RuntimeData:
    """What a loaded config entry holds."""

    status: StatusCoordinator
    forecast: ForecastCoordinator | None


type StormCheckerConfigEntry = ConfigEntry[RuntimeData]


class StatusCoordinator(DataUpdateCoordinator[StormbeaconData]):
    """Polls the status document."""

    config_entry: StormCheckerConfigEntry

    def __init__(self, hass: HomeAssistant, entry: StormCheckerConfigEntry) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass, LOGGER, config_entry=entry, name=DOMAIN, update_interval=STATUS_INTERVAL
        )
        url = entry.options.get(CONF_STATUS_URL) or DEFAULT_STATUS_URL
        self._client = StormbeaconClient(async_get_clientsession(hass), url)

    async def _async_update_data(self) -> StormbeaconData:
        try:
            return await self._client.async_get()
        except StormbeaconError as err:
            raise UpdateFailed(str(err)) from err
