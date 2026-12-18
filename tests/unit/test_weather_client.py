"""
test_weather_client.py
----------------------
WeatherClient and WeatherConfig against a fake transport. No network.
"""

from __future__ import annotations

from types import SimpleNamespace

import httpx
import pytest

from projects.weather.api.client.weather_client import CallBudgetExceeded, WeatherClient
from projects.weather.api.config.weather_config import DEFAULT_USER_AGENT, WeatherConfig

pytestmark = pytest.mark.unit


def _config(max_calls=50):
    return SimpleNamespace(forecast_url="https://forecast.test/v1/forecast", archive_url="https://archive.test/v1/archive",
                           timeout_sec=5, max_calls_per_run=max_calls, user_agent="test-agent")


def _client(handler, max_calls=50):
    return WeatherClient(config=_config(max_calls), transport=httpx.MockTransport(handler))


@pytest.fixture(autouse=True)
def _fresh_config():
    WeatherConfig.reset()
    yield
    WeatherConfig.reset()


def test_forecast_builds_the_request_and_identifies_itself():
    seen = []

    def handler(request):
        seen.append(request)
        return httpx.Response(200, json={"ok": True})

    with _client(handler) as client:
        response = client.get_forecast(52.52, 13.41, ["temperature_2m", "precipitation"], forecast_days=2, timezone="GMT")
    request = seen[0]
    assert response.json() == {"ok": True}
    assert request.url.host == "forecast.test" and request.headers["User-Agent"] == "test-agent"
    q = dict(request.url.params)
    assert q == {"latitude": "52.52", "longitude": "13.41", "hourly": "temperature_2m,precipitation",
                 "forecast_days": "2", "timezone": "GMT"}


def test_history_uses_the_archive_url_and_date_range():
    seen = []
    with _client(lambda r: (seen.append(r), httpx.Response(200, json={}))[1]) as client:
        client.get_history(52.52, 13.41, "2024-01-01", "2024-01-02", ["temperature_2m"])
    assert seen[0].url.host == "archive.test"
    assert dict(seen[0].url.params)["start_date"] == "2024-01-01" and dict(seen[0].url.params)["end_date"] == "2024-01-02"


def test_the_call_budget_stops_a_runaway_loop_before_the_request_is_sent():
    sent = []
    client = _client(lambda r: (sent.append(r), httpx.Response(200, json={}))[1], max_calls=2)
    client.get_forecast(1, 1, ["temperature_2m"])
    client.get_forecast(1, 1, ["temperature_2m"])
    with pytest.raises(CallBudgetExceeded, match="limit is 2"):
        client.get_forecast(1, 1, ["temperature_2m"])
    assert len(sent) == 2 and client.calls_made == 2


def test_an_error_response_is_returned_not_raised():
    client = _client(lambda r: httpx.Response(400, json={"error": True, "reason": "Latitude must be in range of -90 to 90"}))
    response = client.get_forecast(91, 0, ["temperature_2m"])
    assert response.status_code == 400 and response.json()["error"] is True


def test_config_defaults_and_singleton(monkeypatch):
    for name in ("OPEN_METEO_FORECAST_URL", "OPEN_METEO_ARCHIVE_URL", "OPEN_METEO_TIMEOUT_SEC",
                 "OPEN_METEO_MAX_CALLS", "RUN_LIVE_WEATHER"):
        monkeypatch.delenv(name, raising=False)
    WeatherConfig.reset()
    cfg = WeatherConfig()
    assert cfg is WeatherConfig()
    assert cfg.forecast_url == "https://api.open-meteo.com/v1/forecast"
    assert cfg.archive_url == "https://archive-api.open-meteo.com/v1/archive"
    assert cfg.timeout_sec == 15 and cfg.max_calls_per_run == 50 and cfg.live_enabled is False
    assert cfg.user_agent == DEFAULT_USER_AGENT and "WeatherConfig(" in repr(cfg)


def test_config_reads_environment_overrides(monkeypatch):
    monkeypatch.setenv("OPEN_METEO_FORECAST_URL", "http://localhost:9000/forecast/")
    monkeypatch.setenv("OPEN_METEO_MAX_CALLS", "3")
    monkeypatch.setenv("RUN_LIVE_WEATHER", "1")
    WeatherConfig.reset()
    cfg = WeatherConfig()
    assert cfg.forecast_url == "http://localhost:9000/forecast" and cfg.max_calls_per_run == 3 and cfg.live_enabled is True


def test_live_flag_only_accepts_exactly_one(monkeypatch):
    monkeypatch.setenv("RUN_LIVE_WEATHER", "true")
    WeatherConfig.reset()
    assert WeatherConfig().live_enabled is False
