"""
record_open_meteo.py
--------------------
Record a REAL Open-Meteo response and make it the offline fixture and the shape snapshot.

Run on a machine with internet access (one API call):

    python scripts/record_open_meteo.py

Writes projects/weather/api/data/forecast_sample.json (real data replaces the invented sample) and
projects/weather/api/contract/snapshots/forecast_hourly_v1.json with source "recorded".
Review the diff before committing: a recorded snapshot makes the live drift test start asserting.

Data attribution: weather data by Open-Meteo.com, licence CC BY 4.0.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from projects.weather.api.client.weather_client import WeatherClient  # noqa: E402
from projects.weather.api.contract.forecast_contract import SNAPSHOT_REQUEST, assert_valid  # noqa: E402
from shared.contract.shape_diff import save_snapshot, shape_of  # noqa: E402

DATA = ROOT / "projects/weather/api/data/forecast_sample.json"
SNAPSHOT = ROOT / "projects/weather/api/contract/snapshots/forecast_hourly_v1.json"


def main() -> int:
    req = SNAPSHOT_REQUEST
    with WeatherClient() as client:
        response = client.get_forecast(req["latitude"], req["longitude"], req["hourly"], req["forecast_days"])
    response.raise_for_status()
    body = response.json()
    assert_valid(body, req["hourly"], latitude=req["latitude"], longitude=req["longitude"])
    DATA.write_text(json.dumps(body, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    save_snapshot(SNAPSHOT, shape_of(body), source="recorded", request=req)
    print(f"Recorded {len(body['hourly']['time'])} hourly rows.\nWrote {DATA.relative_to(ROOT)}\nWrote {SNAPSHOT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
