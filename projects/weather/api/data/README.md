# Weather fixtures

forecast_sample.json is a REAL response recorded from Open-Meteo on 2026-12-18 (Berlin, one day of hourly data).
It lets the contract checks and unit tests run offline. Weather values change every day, so tests check
structure, units and physical ranges, never exact numbers.

To record a fresh one, run on a machine with internet access:

    python scripts/record_open_meteo.py

That overwrites forecast_sample.json and the stored snapshot (source "recorded"). Review the diff before committing.
