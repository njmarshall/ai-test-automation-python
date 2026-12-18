"""
test_open_meteo_live.py
-----------------------
Contract tests against the real Open-Meteo API. Run with RUN_LIVE_WEATHER=1.

STATUS: written offline on December 17, 2026, never yet run against the live
service. The first run may show that an assumption below (the error body, the
grid snapping of coordinates) needs adjusting. Treat the first failure as a
finding, then fix the test or record the new fact.

Data attribution: weather data by Open-Meteo.com, licence CC BY 4.0.
"""

from __future__ import annotations

import warnings
from pathlib import Path

import pytest

from projects.weather.api.contract.forecast_contract import SNAPSHOT_REQUEST, assert_valid
from shared.contract.shape_diff import compare_shapes, load_snapshot, shape_of

pytestmark = [pytest.mark.weather, pytest.mark.weather_live]

SNAPSHOT = Path(__file__).resolve().parents[1] / "contract" / "snapshots" / "forecast_hourly_v1.json"
HOURLY = SNAPSHOT_REQUEST["hourly"]
LAT, LON = SNAPSHOT_REQUEST["latitude"], SNAPSHOT_REQUEST["longitude"]


def test_forecast_honours_the_contract(weather_client):
    response = weather_client.get_forecast(LAT, LON, HOURLY, forecast_days=1)
    assert response.status_code == 200
    body = response.json()
    assert_valid(body, HOURLY, latitude=LAT, longitude=LON)
    assert len(body["hourly"]["time"]) == 24


def test_past_weather_is_complete_and_never_changes(weather_client):
    """The archive is history: a fixed past range must be complete and identical on every fetch."""
    args = (LAT, LON, "2024-01-01", "2024-01-02", HOURLY)
    first = weather_client.get_history(*args)
    assert first.status_code == 200
    body = first.json()
    assert_valid(body, HOURLY, latitude=LAT, longitude=LON)
    assert len(body["hourly"]["time"]) == 48
    assert all(v is not None for v in body["hourly"]["temperature_2m"]), "archive should have no gaps"
    second = weather_client.get_history(*args)
    assert second.json()["hourly"] == body["hourly"], "past data changed between two fetches"


def test_live_shape_has_not_drifted_from_the_snapshot(weather_client):
    expected, meta = load_snapshot(SNAPSHOT)
    if meta["source"] != "recorded":
        pytest.skip("snapshot is synthetic: run scripts/record_open_meteo.py to record the real shape")
    body = weather_client.get_forecast(LAT, LON, HOURLY, forecast_days=1).json()
    diff = compare_shapes(expected, shape_of(body))
    if diff.verdict == "additive":
        warnings.warn(f"Open-Meteo added to its response (non breaking):\n{diff.summary()}")
    assert diff.verdict != "breaking", f"Open-Meteo changed its response shape:\n{diff.summary()}"


def test_out_of_range_latitude_is_rejected_with_a_reason(weather_client):
    response = weather_client.get_forecast(91, LON, HOURLY)
    assert response.status_code == 400
    body = response.json()
    assert body.get("error") is True and isinstance(body.get("reason"), str) and body["reason"]
