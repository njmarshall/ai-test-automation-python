"""
test_data_guard.py
------------------
Unit tests for DataGuard and the two sheet schemas. In-memory rows only.
"""

from __future__ import annotations

import copy

import openpyxl
import pytest

from shared.guardrails.data_guard import DataGuard, DataGuardError
from shared.guardrails.sheet_schemas import LOAN_SCHEMA, PRIOR_AUTH_SCHEMA

pytestmark = pytest.mark.unit

PROV = {"origin": "Synthetic", "owner": "Neil Marshall", "created_date": "2026-11-11", "last_reviewed": "2026-11-16",
        "enabled": True, "tier": "regression", "risk": "medium"}


def _loan(sid="LOAN-001", amount=10000, term=36, rate=8.5, pay=315.68, interest=1364.48, **extra):
    row = {"scenario_id": sid, "scenario_label": "Standard personal loan", "loan_amount": amount,
           "term_months": term, "annual_rate_pct": rate, "expected_monthly_payment": pay,
           "expected_total_interest": interest, "notes": "", **PROV}
    row.update(extra)
    return row


def _auth(sid="AUTH-001", decision="APPROVED", reason=None, **extra):
    row = {"scenario_id": sid, "scenario_label": "MRI spine", "procedure_code": "72148",
           "procedure_description": "MRI Lumbar Spine", "diagnosis_code": "M54.5",
           "diagnosis_description": "Low back pain", "insurance_plan": "BlueCross PPO",
           "expected_decision": decision, "expected_denial_reason": reason, "notes": None, **PROV}
    row.update(extra)
    return row


def _issues(schema, rows):
    return DataGuard(schema).validate(rows)


# ── the real sheets ───────────────────────────────────────────────────────

@pytest.mark.parametrize("schema, path", [
    (LOAN_SCHEMA, "projects/fintech/api/data/loan_scenarios.xlsx"),
    (PRIOR_AUTH_SCHEMA, "projects/healthcare_fhir/api/data/prior_auth_scenarios.xlsx"),
])
def test_committed_sheets_are_valid(schema, path):
    assert DataGuard(schema).load(path)


# ── November's original loan sheet ────────────────────────────────────────

# Expected values as first typed from an online calculator on November 11, 2026.
# Five of seven were wrong; the tests failed with assertion messages and the cause
# (the sheet, not the code) had to be found by hand.
NOVEMBER_ORIGINAL = [
    ("LOAN-001", 10000, 36, 8.5, 315.56, 1360.08),
    ("LOAN-002", 50000, 60, 6.9, 988.14, 9288.4),
    ("LOAN-003", 2500, 12, 12, 222.14, 165.68),
    ("LOAN-004", 100000, 84, 7.5, 1551.81, 30351.84),
    ("LOAN-005", 1000, 24, 9.9, 46.14, 107.36),
    ("LOAN-006", 5000, 12, 0, 416.67, 0),
    ("LOAN-007", 15000, 48, 24, 487.78, 8373.44),
]


def test_november_sheet_is_caught_row_by_row_with_the_fix():
    rows = [_loan(sid, a, t, r, p, i) for sid, a, t, r, p, i in NOVEMBER_ORIGINAL]
    issues = _issues(LOAN_SCHEMA, rows)
    payment_rows = sorted({i.scenario_id for i in issues if "expected_monthly_payment" in i.message})
    # Five rows had a wrong payment; LOAN-003 was also off by 2 cents.
    assert payment_rows == ["LOAN-001", "LOAN-002", "LOAN-003", "LOAN-004", "LOAN-005", "LOAN-007"]
    first = next(i for i in issues if i.scenario_id == "LOAN-001" and "payment" in i.message)
    assert first.row == 2 and "Use 315.68" in first.message   # names the Excel row and the fix
    assert not any(i.scenario_id == "LOAN-006" for i in issues)


def test_load_raises_one_error_listing_every_problem(tmp_path):
    path = tmp_path / "loans.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    rows = [_loan(sid, a, t, r, p, i) for sid, a, t, r, p, i in NOVEMBER_ORIGINAL]
    ws.append(list(rows[0]))
    for row in rows:
        ws.append(list(row.values()))
    wb.save(path)
    with pytest.raises(DataGuardError) as err:
        DataGuard(LOAN_SCHEMA).load(path)
    text = str(err.value)
    assert "no tests were run" in text
    assert text.count("expected_monthly_payment is") == 6


# ── columns ───────────────────────────────────────────────────────────────

def test_missing_required_column():
    row = _loan()
    del row["term_months"]
    issues = _issues(LOAN_SCHEMA, [row])
    assert any(i.column == "term_months" and "missing" in i.message for i in issues)


def test_typo_in_header_is_caught_with_a_suggestion():
    row = _loan()
    row["loan_amout"] = row.pop("loan_amount")
    messages = [str(i) for i in _issues(LOAN_SCHEMA, [row])]
    assert any("did you mean 'loan_amount'" in m for m in messages)


def test_empty_sheet():
    assert "no data rows" in str(_issues(LOAN_SCHEMA, [])[0])


# ── cells ─────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("field, value, words", [
    ("scenario_id", "Loan 1", "wrong format"),
    ("loan_amount", "ten thousand", "not a number"),
    ("loan_amount", 50, "below the minimum"),
    ("term_months", 36.5, "whole number"),
    ("term_months", 600, "above the maximum"),
    ("annual_rate_pct", -1, "below the minimum"),
    ("scenario_label", "  ", "empty but required"),
    ("created_date", "11/11/2026", "not a date"),
])
def test_bad_loan_cells(field, value, words):
    issues = _issues(LOAN_SCHEMA, [_loan(**{field: value})])
    assert any(i.column == field and words in i.message for i in issues), [str(i) for i in issues]


@pytest.mark.parametrize("field, value", [
    ("procedure_code", "7214"),
    ("procedure_code", "MRI"),
    ("diagnosis_code", "M545"),
    ("diagnosis_code", "U07.1"),   # U codes are reserved in ICD-10-CM, not used here
    ("expected_decision", "APPROVE"),
])
def test_bad_prior_auth_cells(field, value):
    assert any(i.column == field for i in _issues(PRIOR_AUTH_SCHEMA, [_auth(**{field: value})]))


def test_category_three_cpt_code_is_valid():
    assert _issues(PRIOR_AUTH_SCHEMA, [_auth(procedure_code="0582T")]) == []


# ── rows ──────────────────────────────────────────────────────────────────

def test_denied_without_reason():
    issues = _issues(PRIOR_AUTH_SCHEMA, [_auth(decision="DENIED", reason=None)])
    assert any("needs expected_denial_reason" in i.message for i in issues)


def test_approved_with_reason():
    issues = _issues(PRIOR_AUTH_SCHEMA, [_auth(decision="APPROVED", reason="Not covered")])
    assert any("must leave expected_denial_reason empty" in i.message for i in issues)


def test_pending_may_go_either_way():
    assert _issues(PRIOR_AUTH_SCHEMA, [_auth(decision="PENDING", reason="Peer review")]) == []


def test_reviewed_before_created():
    issues = _issues(LOAN_SCHEMA, [_loan(created_date="2026-11-16", last_reviewed="2026-11-01")])
    assert any("earlier than created_date" in i.message for i in issues)


def test_row_rules_skip_rows_with_bad_cells():
    # A non-numeric amount must give one clear message, not a crash in the formula rule.
    issues = _issues(LOAN_SCHEMA, [_loan(amount="abc")])
    assert [i.column for i in issues] == ["loan_amount"]


# ── sheet ─────────────────────────────────────────────────────────────────

def test_duplicate_ids():
    issues = _issues(LOAN_SCHEMA, [_loan(), _loan()])
    dup = [i for i in issues if "duplicate" in i.message]
    assert dup and dup[0].row == 3 and "row 2" in dup[0].message


@pytest.mark.parametrize("cell", ["SSN 123-45-6789", "call 415-555-0100", "jo@example.com", "MRN: 1234567"])
def test_personal_data_is_flagged_without_repeating_it(cell):
    issues = _issues(LOAN_SCHEMA, [_loan(notes=f"Patient note: {cell}")])
    flagged = [i for i in issues if "real personal data" in i.message]
    assert flagged and flagged[0].column == "notes"
    assert cell.split()[-1] not in str(flagged[0])   # the value is never echoed


def test_validate_does_not_change_the_rows():
    rows = [_loan()]
    before = copy.deepcopy(rows)
    _issues(LOAN_SCHEMA, rows)
    assert rows == before


@pytest.mark.parametrize("field, value", [("enabled", "maybe"), ("tier", "nightly"), ("risk", "critical")])
def test_bad_selection_cells(field, value):
    assert any(i.column == field for i in _issues(LOAN_SCHEMA, [_loan(**{field: value})]))


@pytest.mark.parametrize("value", [True, False, "yes", "No", "TRUE", "0"])
def test_enabled_accepts_excel_booleans_and_yes_no(value):
    assert _issues(LOAN_SCHEMA, [_loan(enabled=value)]) == []
