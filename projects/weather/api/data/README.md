# Weather fixtures

forecast_sample.json starts as a HAND MADE sample from Open-Meteo's published response layout. Its numbers are invented.
It exists so the contract checks and unit tests run offline.

To replace it with a real recorded response, run on a machine with internet access:

    python scripts/record_open_meteo.py

That overwrites forecast_sample.json with a real response and the stored snapshot with source "recorded".
