"""Fetching and validating the Stormbeacon document."""

from __future__ import annotations

from datetime import UTC, datetime

from homeassistant.helpers.aiohttp_client import async_get_clientsession
import pytest

from custom_components.lake_constance_storm_checker.api import (
    StormbeaconClient,
    StormbeaconError,
    parse_status,
)

URL = "https://example.test/status.json"


def test_parse_fixture(doc):
    data = parse_status(doc)
    assert data.areas["west"]["level"] == "storm"
    assert data.measurements["water_level"]["cm"] == 279
    assert data.checked_at == datetime(2026, 12, 24, 0, 40, tzinfo=UTC)
    assert not data.is_stale(datetime(2026, 12, 24, 1, 40, tzinfo=UTC))
    assert data.is_stale(datetime(2026, 12, 24, 1, 40, 1, tzinfo=UTC))


def test_measurements_are_optional(doc):
    del doc["measurements"]
    assert parse_status(doc).measurements == {}


def test_backend_without_any_run_is_stale(doc):
    doc["checked_at"] = doc["stale_after"] = None
    assert parse_status(doc).is_stale(datetime(2026, 12, 24, tzinfo=UTC))


@pytest.mark.parametrize(
    "change",
    [
        lambda d: [],
        lambda d: "text",
        lambda d: {k: v for k, v in d.items() if k != "areas"},
        lambda d: d | {"areas": []},
        lambda d: d | {"areas": {"west": "storm"}},
        lambda d: d | {"stale_after": "gestern"},
        lambda d: d | {"stale_after": 5},
        lambda d: d | {"stale_after": "2026-12-24T01:40:00"},
        lambda d: d | {"measurements": []},
    ],
)
def test_malformed_document_raises(doc, change):
    with pytest.raises(StormbeaconError):
        parse_status(change(doc))


async def test_etag_is_reused(hass, aioclient_mock, doc):
    client = StormbeaconClient(async_get_clientsession(hass), URL)
    aioclient_mock.get(URL, json=doc, headers={"ETag": '"a"'})
    first = await client.async_get()
    aioclient_mock.clear_requests()
    aioclient_mock.get(URL, status=304)
    assert await client.async_get() == first
    assert aioclient_mock.mock_calls[-1][3]["If-None-Match"] == '"a"'


@pytest.mark.parametrize(
    "response",
    [
        {"status": 500},
        {"status": 403},
        {"status": 304},  # nothing cached yet
        {"text": "<html>maintenance</html>"},
        {"content": b"\xff\xfe"},
        {"exc": TimeoutError()},
    ],
)
async def test_failures_raise(hass, aioclient_mock, response):
    aioclient_mock.get(URL, **response)
    with pytest.raises(StormbeaconError):
        await StormbeaconClient(async_get_clientsession(hass), URL).async_get()


async def test_error_does_not_leak_token(hass, aioclient_mock):
    url = URL + "?sig=SECRET"
    aioclient_mock.get(url, status=403)
    with pytest.raises(StormbeaconError) as err:
        await StormbeaconClient(async_get_clientsession(hass), url).async_get()
    assert "SECRET" not in str(err.value)
