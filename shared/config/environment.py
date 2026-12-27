"""
environment.py
--------------
Which environment is this test run aimed at?

TEST_ENV names it. Three values are allowed:

  test        The fake or sandbox services (JSONPlaceholder, the HAPI public
              server, local sandboxes). The default, so nothing changes for a
              normal run.
  staging     A real deployed copy of the system with test data.
  production  The live system. Read only checks.

Why it matters: some tests encode how the FAKE behaves, for example
"POST always returns id 101". They are true in test and wrong everywhere else.
Those tests carry @pytest.mark.sandbox_only and run only when TEST_ENV is test.
In staging or production they are skipped, with the reason in the report.

The opposite case is @pytest.mark.staging_only: tests that need a real deployed
system with test data. They run only when TEST_ENV is staging, and are skipped
in test and production, with the reason in the report.

A misspelled TEST_ENV raises an error. A typo must not silently mean "test".
"""

from __future__ import annotations

import os
from typing import Iterable, Optional

import pytest

ENVIRONMENTS = ("test", "staging", "production")
DEFAULT_ENVIRONMENT = "test"


def get_test_env(environ: Optional[dict] = None) -> str:
    env = os.environ if environ is None else environ
    value = (env.get("TEST_ENV") or DEFAULT_ENVIRONMENT).strip().lower()
    if value not in ENVIRONMENTS:
        raise ValueError(f"TEST_ENV={value!r} is not one of {', '.join(ENVIRONMENTS)}")
    return value


def skip_sandbox_only(items: Iterable, environ: Optional[dict] = None) -> int:
    """Skip every @sandbox_only test unless TEST_ENV is test. Returns how many were skipped."""
    env = get_test_env(environ)
    if env == "test":
        return 0
    marker = pytest.mark.skip(reason=f"sandbox_only: relies on fake API behaviour, TEST_ENV={env}")
    skipped = 0
    for item in items:
        if item.get_closest_marker("sandbox_only"):
            item.add_marker(marker)
            skipped += 1
    return skipped


def skip_staging_only(items: Iterable, environ: Optional[dict] = None) -> int:
    """Skip every @staging_only test unless TEST_ENV is staging. Returns how many were skipped."""
    env = get_test_env(environ)
    if env == "staging":
        return 0
    marker = pytest.mark.skip(
        reason=f"staging_only: needs an authorized staging environment, see docstring, TEST_ENV={env}"
    )
    skipped = 0
    for item in items:
        if item.get_closest_marker("staging_only"):
            item.add_marker(marker)
            skipped += 1
    return skipped
