"""States and attributes of all status and measurement entities."""

from __future__ import annotations

from datetime import timedelta

from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.lake_constance_storm_checker.const import DEFAULT_STATUS_URL, DOMAIN

from .conftest import NOW

pytestmark = pytest.mark.freeze_time(NOW)
P = "sensor.lake_constance_"
B = "binary_sensor.lake_constance_"

EXPECTED = {
    P + "west_status": "StormWarning",
    P + "center_status": "StrongWindWarning",
    P + "east_status": "noWarning",
    P + "last_update": "2026-12-24T00:40:00+00:00",
    B + "west_warning": "on",
    B + "center_warning": "on",
    B + "east_warning": "off",
    B + "storm_warning": "on",
    B + "strong_wind_warning": "on",
    P + "west_wind_speed": "46",
    P + "west_wind_gust": "71",
    P + "west_wind_beaufort": "6",
    P + "west_wind_direction": "230",
    P + "center_wind_speed": "33",
    P + "center_wind_gust": "52",
    P + "center_wind_beaufort": "5",
    P + "center_wind_direction": "240",
    P + "east_wind_speed": "16",
    P + "east_wind_gust": "24",
    P + "east_wind_beaufort": "3",
    P + "east_wind_direction": "260",
    P + "water_level": "279",
    P + "water_level_trend": "3",
    P + "water_temperature": "6.1",
    P + "visibility": "65.2",
}
HISTORY = "cm:" + ",".join(str(285 - i // 3) for i in range(30))


async def _setup(hass):
    entry = MockConfigEntry(domain=DOMAIN, version=6)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def _state(hass, entity_id):
    return hass.states.get(entity_id).state


@pytest.mark.parametrize("language", ["en", "de", "ja"])
async def test_ids_and_states_in_every_language(hass, mock_status, language):
    hass.config.language = language
    entry = await _setup(hass)
    states = {s.entity_id: s.state for s in hass.states.async_all(("sensor", "binary_sensor"))}
    assert states.pop(P + "water_level_history") == HISTORY
    assert states == EXPECTED
    for reg in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id):
        assert reg.unique_id == f"{DOMAIN}_{reg.entity_id.split('lake_constance_')[1]}"


@pytest.mark.parametrize(
    ("language", "names"),
    [
        ("de", ("Status West", "Letzte Aktualisierung", "Warnung Mitte", "Sturmwarnung", "Starkwindwarnung", "Wassertemperatur")),
        ("en", ("West Status", "Last Update", "Center Warning", "Storm Warning", "Strong Wind Warning", "Water temperature")),
        ("fr", ("West Status", "Last Update", "Center Warning", "Storm Warning", "Strong Wind Warning", "Water temperature")),
    ],
)
async def test_names(hass, mock_status, language, names):
    hass.config.language = language
    await _setup(hass)
    ids = (P + "west_status", P + "last_update", B + "center_warning", B + "storm_warning",
           B + "strong_wind_warning", P + "water_temperature")
    assert [hass.states.get(i).name for i in ids] == [f"Lake Constance {n}" for n in names]


async def test_attributes(hass, mock_status):
    await _setup(hass)
    west = hass.states.get(P + "west_status").attributes
    assert west["status"] == "StormWarning"
    assert (west["gusts"], west["wind_direction"]) == ("<80 [km/h]", "south-west")
    assert west["since"] == "2026-12-24T00:10:00Z"
    assert "wind" not in west
    assert hass.states.get(B + "west_warning").attributes["status"] == "StormWarning"
    storm = hass.states.get(B + "storm_warning").attributes
    assert storm["areas_with_storm_warning"] == ["west"]
    strong = hass.states.get(B + "strong_wind_warning").attributes
    assert strong["areas_with_strong_wind_warning"] == ["center"]
    wind = hass.states.get(P + "west_wind_speed").attributes
    assert (wind["station"], wind["measured_at"]) == ("Konstanz", "2026-12-24T00:20:00Z")
    assert "DWD" in wind["attribution"]
    trend = hass.states.get(P + "water_level_trend").attributes
    assert trend["reference_at"] == "2026-12-23T23:00:00Z"


async def test_stale_document_is_never_reported_as_no_warning(hass, mock_status, doc):
    doc["stale_after"] = "2026-12-24T00:44:59Z"
    await _setup(hass)
    for area in ("west", "center", "east"):
        assert _state(hass, f"{P}{area}_status") == "UnknownStatus"
        assert _state(hass, f"{B}{area}_warning") == "unknown"
        assert _state(hass, f"{P}{area}_wind_speed") == "unavailable"
    assert _state(hass, B + "storm_warning") == "unknown"
    assert _state(hass, P + "water_level") == "unavailable"
    assert _state(hass, P + "last_update") == "2026-12-24T00:40:00+00:00"


async def test_unknown_level_and_missing_area(hass, mock_status, doc):
    doc["areas"]["west"]["level"] = "hurricane"
    del doc["areas"]["east"]
    await _setup(hass)
    assert _state(hass, P + "west_status") == "UnknownStatus"
    assert _state(hass, P + "east_status") == "UnknownStatus"
    assert _state(hass, B + "east_warning") == "unknown"
    # center has strong wind, so that is certain; storm is not
    assert _state(hass, B + "strong_wind_warning") == "on"
    assert _state(hass, B + "storm_warning") == "unknown"


async def test_document_without_measurements(hass, mock_status, doc):
    del doc["measurements"]
    for area in doc["areas"].values():
        del area["wind"]
    await _setup(hass)
    for entity_id in EXPECTED | {P + "water_level_history": ""}:
        legacy = entity_id.endswith(("_status", "_warning", "_update"))
        assert (_state(hass, entity_id) == "unavailable") is not legacy, entity_id


async def test_one_missing_value_affects_only_its_sensor(hass, mock_status, doc):
    del doc["areas"]["west"]["wind"]["direction_deg"]  # calm
    doc["measurements"]["water_temperature"] = []
    doc["measurements"]["water_level"].pop("history_30d")
    await _setup(hass)
    gone = {"west_wind_direction", "water_temperature", "water_level_trend", "water_level_history"}
    for entity_id, value in EXPECTED.items():
        key = entity_id.split("lake_constance_")[1]
        assert _state(hass, entity_id) == ("unavailable" if key in gone else value)


async def test_malformed_measurements_do_not_break_warnings(hass, mock_status, doc):
    doc["measurements"] = {
        "visibility": "far",
        "water_level": {"cm": "high", "history_30d": [None, {"at": "x"}, {"cm": 3}]},
        "water_temperature": {"celsius": 6},
    }
    doc["areas"]["west"]["wind"] = 5
    await _setup(hass)
    assert _state(hass, P + "west_status") == "StormWarning"
    for key in ("visibility", "water_level", "water_level_trend", "water_level_history",
                "water_temperature", "west_wind_speed"):
        assert _state(hass, P + key) == "unavailable"


@pytest.mark.parametrize(
    ("last_at", "expected"),
    [
        ("2026-12-22T23:00:00Z", "3"),  # yesterday midnight
        ("2026-12-21T23:00:00Z", "unavailable"),  # older than 48 h
    ],
)
async def test_trend_reference_age(hass, mock_status, doc, last_at, expected):
    doc["measurements"]["water_level"]["history_30d"] = [{"at": last_at, "cm": 276}]
    await _setup(hass)
    assert _state(hass, P + "water_level_trend") == expected


async def test_outage_and_recovery(hass, mock_status, doc, freezer):
    await _setup(hass)
    mock_status.clear_requests()
    mock_status.get(DEFAULT_STATUS_URL, status=500)
    freezer.tick(timedelta(minutes=6))
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done(wait_background_tasks=True)
    assert _state(hass, P + "west_status") == "unavailable"

    mock_status.clear_requests()
    mock_status.get(DEFAULT_STATUS_URL, json=doc)
    freezer.tick(timedelta(minutes=6))
    async_fire_time_changed(hass, dt_util.utcnow())
    await hass.async_block_till_done(wait_background_tasks=True)
    assert _state(hass, P + "west_status") == "StormWarning"
