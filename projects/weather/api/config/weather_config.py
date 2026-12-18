"""
weather_config.py
-----------------
Singleton configuration for the Open-Meteo weather suite.

Open-Meteo terms (checked December 17, 2026): the free API is for non commercial
use, under 10,000 calls a day, 5,000 an hour and 600 a minute, with CC BY 4.0
attribution. The suite keeps a call budget per run so a loop can never come
near those limits. See projects/weather/README.md.

Environment variables
---------------------
    OPEN_METEO_FORECAST_URL   default https://api.open-meteo.com/v1/forecast
    OPEN_METEO_ARCHIVE_URL    default https://archive-api.open-meteo.com/v1/archive
    OPEN_METEO_TIMEOUT_SEC    default 15
    OPEN_METEO_MAX_CALLS      calls allowed per client, default 50
    RUN_LIVE_WEATHER          set to 1 to run the live tests (default: they skip)
"""

from __future__ import annotations

import os
import threading

DEFAULT_USER_AGENT = (
    "ai-test-automation-python weather contract tests "
    "(portfolio project, github.com/njmarshall/ai-test-automation-python)"
)


class WeatherConfig:
    _instance: "WeatherConfig | None" = None
    _lock: threading.Lock = threading.Lock()

    def __new__(cls) -> "WeatherConfig":
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    instance = super().__new__(cls)
                    instance._load()
                    cls._instance = instance
        return cls._instance

    def _load(self) -> None:
        self.forecast_url: str = os.getenv(
            "OPEN_METEO_FORECAST_URL", "https://api.open-meteo.com/v1/forecast").rstrip("/")
        self.archive_url: str = os.getenv(
            "OPEN_METEO_ARCHIVE_URL", "https://archive-api.open-meteo.com/v1/archive").rstrip("/")
        self.timeout_sec: float = float(os.getenv("OPEN_METEO_TIMEOUT_SEC", "15"))
        self.max_calls_per_run: int = int(os.getenv("OPEN_METEO_MAX_CALLS", "50"))
        self.user_agent: str = DEFAULT_USER_AGENT
        self.live_enabled: bool = os.getenv("RUN_LIVE_WEATHER", "") == "1"

    @classmethod
    def reset(cls) -> None:
        """Test helper: drop the singleton so environment overrides take effect."""
        with cls._lock:
            cls._instance = None

    def __repr__(self) -> str:
        return (f"WeatherConfig(forecast_url={self.forecast_url!r}, archive_url={self.archive_url!r}, "
                f"timeout_sec={self.timeout_sec}, max_calls_per_run={self.max_calls_per_run})")
