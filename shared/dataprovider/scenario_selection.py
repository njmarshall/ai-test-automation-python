"""
scenario_selection.py
---------------------
Turns analyst-owned sheet rows into pytest parameters, honouring the
analyst's selection columns:

  enabled = no      -> the row is skipped, and the skip names its owner
  tier    = smoke   -> marked @smoke        (pytest -m smoke)
  tier    = regression -> marked @regression
  risk    = high    -> marked @high_risk    (pytest -m high_risk)

So an analyst can switch a scenario off, or put it in the fast smoke run,
by editing the sheet. No code change, and DataGuard checks the values.
"""

from __future__ import annotations

from typing import Any, Dict, List

import pytest

from shared.guardrails.data_guard import parse_bool

_TIER_MARKS = {"smoke": pytest.mark.smoke, "regression": pytest.mark.regression}


def as_params(rows: List[Dict[str, Any]], id_column: str = "scenario_id") -> list:
    params = []
    for row in rows:
        marks = []
        tier_mark = _TIER_MARKS.get(str(row.get("tier", "")).strip())
        if tier_mark:
            marks.append(tier_mark)
        if str(row.get("risk", "")).strip() == "high":
            marks.append(pytest.mark.high_risk)
        if parse_bool(row.get("enabled", True)) is False:
            owner = row.get("owner") or "the sheet owner"
            marks.append(pytest.mark.skip(reason=f"disabled in the sheet by {owner}"))
        params.append(pytest.param(row, id=str(row[id_column]), marks=marks))
    return params
