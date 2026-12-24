"""Diagnostics download."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from .const import CONF_STATUS_URL
from .coordinator import StormCheckerConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: StormCheckerConfigEntry
) -> dict[str, Any]:
    """Return the options (without the address, it may contain a token) and all data."""
    runtime = entry.runtime_data
    return {
        "options": async_redact_data(dict(entry.options), {CONF_STATUS_URL}),
        "last_update_success": runtime.status.last_update_success,
        "status": asdict(runtime.status.data),
        "forecast": runtime.forecast.data if runtime.forecast else None,
    }
