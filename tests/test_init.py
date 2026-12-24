"""Setup, migration and unloading."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import entity_registry as er
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.lake_constance_storm_checker.const import (
    CONF_STATUS_URL,
    DEFAULT_STATUS_URL,
    DOMAIN,
)

from .conftest import NOW

# Everything release 0.0.7 created
LEGACY = [
    ("sensor", "west_status"),
    ("sensor", "center_status"),
    ("sensor", "east_status"),
    ("sensor", "last_update"),
    ("binary_sensor", "west_warning"),
    ("binary_sensor", "center_warning"),
    ("binary_sensor", "east_warning"),
    ("binary_sensor", "storm_warning"),
    ("binary_sensor", "strong_wind_warning"),
]


@pytest.mark.freeze_time(NOW)
async def test_migration_keeps_entities(hass, mock_status):
    entry = MockConfigEntry(
        domain=DOMAIN,
        version=5,
        title="Lake Constance Storm Checker",
        data={"base_url": "https://old.example", "api_code": "secret"},
    )
    entry.add_to_hass(hass)
    registry = er.async_get(hass)
    before = {}
    for platform, key in LEGACY:
        # One of them was renamed by the user
        object_id = "my_own_name" if key == "west_status" else f"lake_constance_{key}"
        before[key] = registry.async_get_or_create(
            platform, DOMAIN, f"{DOMAIN}_{key}", suggested_object_id=object_id, config_entry=entry
        )

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.version == 6
    assert dict(entry.data) == {}
    for platform, key in LEGACY:
        after = registry.async_get_entity_id(platform, DOMAIN, f"{DOMAIN}_{key}")
        assert after == before[key].entity_id
        assert hass.states.get(after).state not in ("unavailable", "unknown")
    assert hass.states.get("sensor.my_own_name").state == "StormWarning"


async def test_newer_version_is_not_loaded(hass, mock_status):
    entry = MockConfigEntry(domain=DOMAIN, version=7)
    entry.add_to_hass(hass)
    assert not await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.MIGRATION_ERROR


async def test_retry_when_server_is_down(hass, aioclient_mock):
    aioclient_mock.get(DEFAULT_STATUS_URL, status=503)
    entry = MockConfigEntry(domain=DOMAIN, version=6)
    entry.add_to_hass(hass)
    assert not await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_custom_address_and_unload(hass, aioclient_mock, doc):
    aioclient_mock.get("https://example.test/s.json", json=doc)
    entry = MockConfigEntry(
        domain=DOMAIN, version=6, options={CONF_STATUS_URL: "https://example.test/s.json"}
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED
