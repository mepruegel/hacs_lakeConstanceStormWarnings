"""Shared fixtures."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMockResponse

from custom_components.lake_constance_storm_checker.const import DEFAULT_STATUS_URL

NOW = "2026-12-24T00:45:00+00:00"
_DOC = json.loads((Path(__file__).parent / "fixtures" / "status.json").read_text("utf-8"))


@pytest.fixture(autouse=True)
def _custom_integrations(enable_custom_integrations):
    """Load the integration from custom_components."""


@pytest.fixture
def doc() -> dict:
    """A status document that tests may modify."""
    return copy.deepcopy(_DOC)


@pytest.fixture
def mock_status(aioclient_mock, doc):
    """Serve `doc` (as it is at request time) at the default address."""

    async def respond(method, url, data):
        return AiohttpClientMockResponse(method, url, json=doc)

    aioclient_mock.get(DEFAULT_STATUS_URL, side_effect=respond)
    return aioclient_mock
