"""
test_scenario_selection.py
--------------------------
The analyst's enabled, tier and risk columns become pytest marks and skips.
"""

from __future__ import annotations

import textwrap

import pytest

from shared.dataprovider.scenario_selection import as_params

pytestmark = pytest.mark.unit


def _marks(param):
    return {m.name for m in param.marks}


def test_tier_and_risk_become_marks():
    p = as_params([{"scenario_id": "A-1", "enabled": True, "tier": "smoke", "risk": "high"}])[0]
    assert p.id == "A-1" and _marks(p) == {"smoke", "high_risk"}


def test_regression_and_full_tiers():
    regression, full = as_params([{"scenario_id": "A-1", "tier": "regression", "risk": "low"},
                                  {"scenario_id": "A-2", "tier": "full", "risk": "medium"}])
    assert _marks(regression) == {"regression"} and _marks(full) == set()


@pytest.mark.parametrize("value", [False, "no", "No"])
def test_disabled_rows_are_skipped_with_the_owner_named(value):
    p = as_params([{"scenario_id": "A-1", "enabled": value, "owner": "Dana Analyst"}])[0]
    skip = next(m for m in p.marks if m.name == "skip")
    assert "Dana Analyst" in skip.kwargs["reason"]


def test_end_to_end_marker_selection(pytester):
    pytester.makeini("[pytest]\nasyncio_default_fixture_loop_scope = function\n"
                       "markers =\n    smoke: s\n    regression: r\n    high_risk: h\n")
    pytester.makepyfile(textwrap.dedent("""
        import pytest
        from shared.dataprovider.scenario_selection import as_params
        ROWS = [
            {"scenario_id": "S-1", "enabled": True,  "tier": "smoke",      "risk": "high"},
            {"scenario_id": "S-2", "enabled": True,  "tier": "regression", "risk": "low"},
            {"scenario_id": "S-3", "enabled": False, "tier": "smoke",      "risk": "low", "owner": "Dana"},
        ]
        @pytest.mark.parametrize("row", as_params(ROWS))
        def test_row(row):
            assert row
    """))
    pytester.runpytest("-m", "smoke").assert_outcomes(passed=1, skipped=1)
    pytester.runpytest("-m", "high_risk").assert_outcomes(passed=1)
    pytester.runpytest().assert_outcomes(passed=2, skipped=1)
