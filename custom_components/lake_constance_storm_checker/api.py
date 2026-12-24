"""Client for the Stormbeacon status document."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import json
from typing import Any

import aiohttp

from homeassistant.util import dt as dt_util

TIMEOUT = aiohttp.ClientTimeout(total=20)


class StormbeaconError(Exception):
    """The document could not be fetched or is not usable."""


@dataclass(frozen=True)
class StormbeaconData:
    """A validated status document. Fields inside areas and measurements may be missing."""

    areas: dict[str, dict[str, Any]]
    measurements: dict[str, Any]
    checked_at: datetime | None
    stale_after: datetime | None

    def is_stale(self, now: datetime) -> bool:
        """Return True if nobody has confirmed the document for too long."""
        return self.stale_after is None or now > self.stale_after


def parse_time(value: Any) -> datetime | None:
    """Parse an ISO timestamp with time zone, None if it is anything else."""
    if not isinstance(value, str):
        return None
    parsed = dt_util.parse_datetime(value)
    return parsed if parsed is not None and parsed.tzinfo is not None else None


def _document_time(raw: dict[str, Any], key: str) -> datetime | None:
    if raw.get(key) is None:
        return None  # the backend has not completed a run yet
    if (parsed := parse_time(raw[key])) is None:
        raise StormbeaconError(f"invalid {key}")
    return parsed


def parse_status(raw: object) -> StormbeaconData:
    """Validate the decoded JSON document."""
    if not isinstance(raw, dict):
        raise StormbeaconError("not a status document")
    areas = raw.get("areas")
    if not isinstance(areas, dict) or not all(isinstance(a, dict) for a in areas.values()):
        raise StormbeaconError("status document without areas")
    measurements = raw.get("measurements", {})
    if not isinstance(measurements, dict):
        raise StormbeaconError("invalid measurements")
    return StormbeaconData(
        areas=areas,
        measurements=measurements,
        checked_at=_document_time(raw, "checked_at"),
        stale_after=_document_time(raw, "stale_after"),
    )


class StormbeaconClient:
    """Fetches the document, using the ETag to avoid needless transfers."""

    def __init__(self, session: aiohttp.ClientSession, url: str) -> None:
        """Initialize the client."""
        self._session = session
        self._url = url
        self._etag: str | None = None
        self._last: StormbeaconData | None = None

    async def async_get(self) -> StormbeaconData:
        """Return the current document. Error texts never contain the address (token)."""
        headers = {"If-None-Match": self._etag} if self._etag and self._last else {}
        try:
            async with self._session.get(self._url, headers=headers, timeout=TIMEOUT) as resp:
                if resp.status == 304 and self._last is not None:
                    return self._last
                if resp.status != 200:
                    raise StormbeaconError(f"server returned HTTP {resp.status}")
                data = parse_status(json.loads(await resp.text()))
                self._etag = resp.headers.get("ETag")
        except TimeoutError as err:
            raise StormbeaconError("timeout") from err
        except aiohttp.ClientError as err:
            raise StormbeaconError(f"connection failed ({type(err).__name__})") from err
        except ValueError as err:  # invalid address, JSON or encoding
            raise StormbeaconError("response is not valid JSON") from err
        self._last = data
        return data
