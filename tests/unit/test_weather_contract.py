"""
test_weather_contract.py
------------------------
The Open-Meteo hourly contract, checked on the offline sample. No network.
Each test breaks one promise and expects the contract to name it.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from projects.weather.api.contract.forecast_contract import SNAPSHOT_REQUEST, assert_valid, check_response
from shared.contract.shape_diff import compare_shapes, load_snapshot, shape_of

pytestmark = pytest.mark.unit

API = Path("projects/weather/api")
HOURLY = SNAPSHOT_REQUEST["hourly"]
LAT, LON = SNAPSHOT_REQUEST["latitude"], SNAPSHOT_REQUEST["longitude"]


@pytest.fixture
def sample():
    return json.loads((API / "data" / "forecast_sample.json").read_text(encoding="utf-8"))


def _problems(body, **kw):
    return check_response(body, HOURLY, latitude=LAT, longitude=LON, **kw)


def test_the_sample_honours_the_contract(sample):
    assert _problems(sample) == []
    assert len(sample["hourly"]["time"]) == 24


def test_the_stored_snapshot_matches_the_sample(sample):
    expected, meta = load_snapshot(API / "contract" / "snapshots" / "forecast_hourly_v1.json")
    assert compare_shapes(expected, shape_of(sample)).verdict == "identical"
    assert meta["source"] in ("synthetic", "recorded") and meta["request"] == SNAPSHOT_REQUEST


@pytest.mark.parametrize("field", ["latitude", "elevation", "generationtime_ms", "timezone", "hourly", "hourly_units"])
def test_a_missing_top_level_field_is_named(sample, field):
    del sample[field]
    assert any(f"missing top level field {field!r}" in p for p in _problems(sample))


def test_a_wrong_top_level_type_is_named(sample):
    sample["timezone"] = 0
    assert any("timezone is number, expected string" in p for p in _problems(sample))


def test_not_an_object_is_one_problem():
    assert check_response([], HOURLY) == ["response is array, expected a JSON object"]


def test_coordinates_may_snap_to_the_grid_but_not_move_far(sample):
    sample["latitude"] = 52.6
    assert _problems(sample) == []
    sample["latitude"] = 40.0
    assert any("latitude is 40.0, requested 52.52" in p for p in _problems(sample))


def test_a_missing_hourly_object_stops_after_the_top_level_report(sample):
    sample["hourly"] = "none"
    problems = _problems(sample)
    assert any("hourly is string, expected object" in p for p in problems) and len(problems) == 1


def test_time_must_have_the_right_format(sample):
    sample["hourly"]["time"][3] = "2026-01-01 03:00"
    assert any("not YYYY-MM-DDTHH:MM" in p for p in _problems(sample))


def test_time_must_step_by_one_hour(sample):
    sample["hourly"]["time"][5], sample["hourly"]["time"][6] = sample["hourly"]["time"][6], sample["hourly"]["time"][5]
    assert any("does not step by one hour" in p for p in _problems(sample))
    gap = copy.deepcopy(sample)
    gap["hourly"]["time"] = [t for i, t in enumerate(sample["hourly"]["time"]) if i != 7]
    assert any("does not step by one hour" in p for p in _problems(gap))


def test_empty_time_is_a_problem(sample):
    sample["hourly"]["time"] = []
    assert any("hourly.time is missing or empty" in p for p in _problems(sample))


def test_every_variable_must_match_the_length_of_time(sample):
    sample["hourly"]["temperature_2m"].pop()
    assert any("temperature_2m has 23 values but hourly.time has 24" in p for p in _problems(sample))


def test_a_requested_variable_must_be_present_with_a_unit(sample):
    del sample["hourly"]["precipitation"]
    assert any("'precipitation' is missing from hourly" in p for p in _problems(sample))
    other = copy.deepcopy(sample)
    del other["hourly_units"]["wind_speed_10m"]
    assert any("'wind_speed_10m' is missing from hourly_units" in p for p in _problems(other))


def test_a_unit_switch_is_named_and_skips_the_range_check(sample):
    sample["hourly_units"]["temperature_2m"] = "°F"
    sample["hourly"]["temperature_2m"][0] = 99.0
    problems = _problems(sample)
    assert any("hourly_units.temperature_2m is '°F', expected '°C'" in p for p in problems)
    assert not any("outside" in p for p in problems)


@pytest.mark.parametrize("variable,bad", [("temperature_2m", 99.0), ("temperature_2m", -91.0),
                                          ("relative_humidity_2m", 101), ("precipitation", -0.1),
                                          ("wind_speed_10m", -3)])
def test_values_outside_physical_limits_are_named(sample, variable, bad):
    sample["hourly"][variable][2] = bad
    assert any(f"hourly.{variable} has 1 value(s) outside" in p for p in _problems(sample))


@pytest.mark.parametrize("variable,edge", [("temperature_2m", -90.0), ("temperature_2m", 60.0),
                                           ("relative_humidity_2m", 0), ("relative_humidity_2m", 100),
                                           ("precipitation", 0.0), ("wind_speed_10m", 0)])
def test_the_limits_themselves_are_allowed(sample, variable, edge):
    sample["hourly"][variable][4] = edge
    assert _problems(sample) == []


def test_values_must_be_numbers_or_null(sample):
    sample["hourly"]["temperature_2m"][1] = "3.4"
    assert any("has non numbers, first: '3.4'" in p for p in _problems(sample))
    flag = copy.deepcopy(sample)
    flag["hourly"]["temperature_2m"][1] = True
    assert any("has non numbers" in p for p in _problems(flag))


def test_some_nulls_are_allowed_but_all_null_is_not(sample):
    sample["hourly"]["precipitation"][0] = None
    assert _problems(sample) == []
    sample["hourly"]["precipitation"] = [None] * 24
    assert any("hourly.precipitation is entirely null" in p for p in _problems(sample))


def test_a_variable_that_is_not_an_array_is_named(sample):
    sample["hourly"]["wind_speed_10m"] = 5
    assert any("hourly.wind_speed_10m is number, expected array" in p for p in _problems(sample))


def test_a_variable_with_no_known_unit_or_range_passes_when_well_formed(sample):
    sample["hourly"]["dew_point_2m"] = [1.0] * 24
    sample["hourly_units"]["dew_point_2m"] = "°C"
    assert check_response(sample, HOURLY + ["dew_point_2m"], latitude=LAT, longitude=LON) == []


def test_assert_valid_lists_every_problem_at_once(sample):
    sample["hourly"]["temperature_2m"][0] = 99.0
    del sample["elevation"]
    with pytest.raises(AssertionError) as err:
        assert_valid(sample, HOURLY)
    text = str(err.value)
    assert "Open-Meteo contract broken" in text and "elevation" in text and "temperature_2m" in text
    assert_valid(json.loads((API / "data" / "forecast_sample.json").read_text(encoding="utf-8")), HOURLY)
