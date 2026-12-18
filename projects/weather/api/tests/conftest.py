"""
conftest.py
-----------
Fixtures for the Open-Meteo weather suite.

Live tests call a public service we do not own, so they run only when
RUN_LIVE_WEATHER=1 (the nightly job sets it). Without it they skip, which keeps
offline runs green and the call count far below the service's free limits.
"""

from __future__ import annotations

import pytest

from projects.weather.api.client.weather_client import WeatherClient
from projects.weather.api.config.weather_config import WeatherConfig


def pytest_collection_modifyitems(config, items):
    if WeatherConfig().live_enabled:
        return
    skip = pytest.mark.skip(reason="live Open-Meteo test: set RUN_LIVE_WEATHER=1 to run")
    for item in items:
        if item.get_closest_marker("weather_live"):
            item.add_marker(skip)


@pytest.fixture(scope="session")
def weather_client() -> WeatherClient:       # type: ignore
    client = WeatherClient()
    yield client
    client.close()
