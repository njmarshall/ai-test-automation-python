# Weather (Open-Meteo)

Contract and drift tests for a real public API: https://open-meteo.com

| Piece | What it does |
|---|---|
| `api/client/weather_client.py` | Facade over the forecast and historical archive endpoints, with a per run call budget |
| `api/contract/forecast_contract.py` | The promises the suite expects: required fields, hourly steps, units, value ranges, equal array lengths |
| `shared/contract/shape_diff.py` | Generic structure diff: added, removed, widened, narrowed, changed. Breaking or additive, decided by code |
| `api/contract/snapshots/` | The stored response shape the live drift test compares against |
| `api/tests/test_open_meteo_live.py` | Live tests, skipped unless `RUN_LIVE_WEATHER=1` |

## Running

Offline (always safe): `pytest -m unit`

Live (calls the real service, a handful of requests): `RUN_LIVE_WEATHER=1 pytest projects/weather -m weather`

## Honest status

The suite was written without network access. The unit tests pass offline. The live tests have not yet run
against the real service, and the stored snapshot is `synthetic` until `python scripts/record_open_meteo.py`
records the real shape. Until then the live drift test skips on purpose.

## Terms

Checked December 17, 2026. The free API is for non commercial use, under 10,000 calls a day, 5,000 an hour and
600 a minute, and the data is licensed CC BY 4.0, so attribution is required. This is a portfolio project.
Do not point a paid client project at the free endpoint. The client stops after 50 calls per run by default.

Weather data by [Open-Meteo.com](https://open-meteo.com), licensed under CC BY 4.0.
