"""
forecast_contract.py
--------------------
What the suite expects of an Open-Meteo hourly response, as plain checks.

check_response() returns a list of problems, empty when the response honours
the contract. assert_valid() raises one AssertionError that lists them all, so
a failing run shows every broken promise at once.

Assumes the API default timezone (GMT), where hourly timestamps step by exactly
one hour. Value ranges are physical sanity limits for the DEFAULT units, not
forecasts: they catch a unit switch or a corrupted feed, not a wrong prediction.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Sequence

from shared.contract.shape_diff import type_name

# The request the stored snapshot and the live tests are built around.
SNAPSHOT_REQUEST: Dict[str, Any] = {
    "latitude": 52.52, "longitude": 13.41,          # Berlin
    "hourly": ["temperature_2m", "relative_humidity_2m", "precipitation", "wind_speed_10m"],
    "forecast_days": 1,
}

REQUIRED_TOP_LEVEL = {
    "latitude": "number", "longitude": "number", "elevation": "number",
    "generationtime_ms": "number", "utc_offset_seconds": "number",
    "timezone": "string", "timezone_abbreviation": "string",
    "hourly": "object", "hourly_units": "object",
}

EXPECTED_UNITS = {
    "temperature_2m": "°C", "relative_humidity_2m": "%", "precipitation": "mm",
    "wind_speed_10m": "km/h", "cloud_cover": "%", "surface_pressure": "hPa",
}

RANGES = {
    "temperature_2m": (-90.0, 60.0), "relative_humidity_2m": (0.0, 100.0),
    "precipitation": (0.0, 500.0), "wind_speed_10m": (0.0, 400.0),
    "cloud_cover": (0.0, 100.0), "surface_pressure": (300.0, 1100.0),
}

_TIME_FORMAT = "%Y-%m-%dT%H:%M"
_TIME_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$")
_GRID_TOLERANCE_DEGREES = 0.25     # the API snaps to a model grid


def _check_time(times: Any) -> List[str]:
    if not isinstance(times, list) or not times:
        return ["hourly.time is missing or empty"]
    bad = [t for t in times if not (isinstance(t, str) and _TIME_PATTERN.match(t))]
    if bad:
        return [f"hourly.time has {len(bad)} value(s) that are not YYYY-MM-DDTHH:MM, first: {bad[0]!r}"]
    stamps = [datetime.strptime(t, _TIME_FORMAT) for t in times]
    for earlier, later in zip(stamps, stamps[1:]):
        if later - earlier != timedelta(hours=1):
            return [f"hourly.time does not step by one hour at {earlier:%Y-%m-%dT%H:%M} -> {later:%Y-%m-%dT%H:%M}"]
    return []


def _check_variable(name: str, values: Any, unit: Any, length: int) -> List[str]:
    if not isinstance(values, list):
        return [f"hourly.{name} is {type_name(values)}, expected array"]
    problems: List[str] = []
    if len(values) != length:
        problems.append(f"hourly.{name} has {len(values)} values but hourly.time has {length}")
    expected_unit = EXPECTED_UNITS.get(name)
    if expected_unit is not None and unit != expected_unit:
        problems.append(f"hourly_units.{name} is {unit!r}, expected {expected_unit!r}")
    wrong = [v for v in values if v is not None and type_name(v) != "number"]
    if wrong:
        problems.append(f"hourly.{name} has non numbers, first: {wrong[0]!r}")
        return problems
    numbers = [v for v in values if v is not None]
    if values and not numbers:
        problems.append(f"hourly.{name} is entirely null")
    low_high = RANGES.get(name)
    if low_high and (expected_unit is None or unit == expected_unit):
        low, high = low_high
        outside = [v for v in numbers if not low <= v <= high]
        if outside:
            problems.append(f"hourly.{name} has {len(outside)} value(s) outside {low} to {high}, first: {outside[0]}")
    return problems


def check_response(body: Any, requested_hourly: Sequence[str], *,
                   latitude: Optional[float] = None, longitude: Optional[float] = None) -> List[str]:
    """Return every way `body` breaks the contract. Empty list means it holds."""
    if not isinstance(body, dict):
        return [f"response is {type_name(body)}, expected a JSON object"]
    problems: List[str] = []
    for key, expected in REQUIRED_TOP_LEVEL.items():
        if key not in body:
            problems.append(f"missing top level field {key!r}")
        elif type_name(body[key]) != expected:
            problems.append(f"{key} is {type_name(body[key])}, expected {expected}")
    for key, requested in (("latitude", latitude), ("longitude", longitude)):
        got = body.get(key)
        if requested is not None and type_name(got) == "number" and abs(got - requested) > _GRID_TOLERANCE_DEGREES:
            problems.append(f"{key} is {got}, requested {requested}")
    hourly, units = body.get("hourly"), body.get("hourly_units")
    if not isinstance(hourly, dict) or not isinstance(units, dict):
        return problems
    problems += _check_time(hourly.get("time"))
    length = len(hourly["time"]) if isinstance(hourly.get("time"), list) else 0
    for name in requested_hourly:
        if name not in hourly:
            problems.append(f"requested variable {name!r} is missing from hourly")
            continue
        if name not in units:
            problems.append(f"requested variable {name!r} is missing from hourly_units")
        problems += _check_variable(name, hourly[name], units.get(name), length)
    return problems


def assert_valid(body: Any, requested_hourly: Sequence[str], **kwargs: Any) -> None:
    problems = check_response(body, requested_hourly, **kwargs)
    assert not problems, "Open-Meteo contract broken:\n  " + "\n  ".join(problems)
