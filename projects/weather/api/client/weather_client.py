"""
weather_client.py
-----------------
Facade over httpx for the Open-Meteo forecast and historical archive APIs.

Pattern : Facade. Tests ask for a forecast or a history; they never build URLs.
Safety  : a per client call budget (OPEN_METEO_MAX_CALLS, default 50) raises
          CallBudgetExceeded before the free tier's limits can be approached.
          A custom User-Agent identifies the project to the service.
"""

from __future__ import annotations

from typing import Any, Dict, Optional, Sequence

import httpx

from projects.weather.api.config.weather_config import WeatherConfig


class CallBudgetExceeded(RuntimeError):
    """The client was asked for more calls than OPEN_METEO_MAX_CALLS allows."""


class WeatherClient:
    def __init__(self, config: Optional[WeatherConfig] = None,
                 transport: Optional[httpx.BaseTransport] = None) -> None:
        self._cfg = config or WeatherConfig()
        self._session = httpx.Client(
            headers={"Accept": "application/json", "User-Agent": self._cfg.user_agent},
            timeout=self._cfg.timeout_sec,
            transport=transport,
        )
        self.calls_made = 0

    def _get(self, url: str, params: Dict[str, Any]) -> httpx.Response:
        if self.calls_made >= self._cfg.max_calls_per_run:
            raise CallBudgetExceeded(
                f"{self.calls_made} calls already made; limit is {self._cfg.max_calls_per_run} "
                "(OPEN_METEO_MAX_CALLS). The free API allows far more, this guard keeps a loop honest.")
        self.calls_made += 1
        return self._session.get(url, params=params)

    def get_forecast(self, latitude: float, longitude: float, hourly: Sequence[str],
                     forecast_days: int = 1, **extra: Any) -> httpx.Response:
        """GET /v1/forecast with hourly variables."""
        params = {"latitude": latitude, "longitude": longitude,
                  "hourly": ",".join(hourly), "forecast_days": forecast_days, **extra}
        return self._get(self._cfg.forecast_url, params)

    def get_history(self, latitude: float, longitude: float, start_date: str, end_date: str,
                    hourly: Sequence[str], **extra: Any) -> httpx.Response:
        """GET /v1/archive for a past date range (ISO dates)."""
        params = {"latitude": latitude, "longitude": longitude, "start_date": start_date,
                  "end_date": end_date, "hourly": ",".join(hourly), **extra}
        return self._get(self._cfg.archive_url, params)

    def close(self) -> None:
        self._session.close()

    def __enter__(self) -> "WeatherClient":
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()
