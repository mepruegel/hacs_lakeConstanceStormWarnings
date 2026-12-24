"""Constants for the Lake Constance Storm Checker integration."""

from __future__ import annotations

from datetime import timedelta
import logging
from typing import Final

DOMAIN: Final = "lake_constance_storm_checker"
LOGGER = logging.getLogger(__package__)

# Not copied into config entries, so a new address reaches everyone with an update.
DEFAULT_STATUS_URL: Final = "https://stormbeacon.azurewebsites.net/api/v1/status"

CONF_WEATHER_ENTITY: Final = "weather_entity"
CONF_STATUS_URL: Final = "status_url"

STATUS_INTERVAL: Final = timedelta(minutes=5)
FORECAST_INTERVAL: Final = timedelta(hours=1)

AREAS: Final = ("west", "center", "east")

ATTRIBUTION: Final = (
    "Quellen: Deutscher Wetterdienst (DWD), WSV/PEGELONLINE, "
    "Gewässerkundlicher Dienst Bayern"
)
