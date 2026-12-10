"""
test_test_data_agent.py
-----------------------
Unit tests for TestDataAgent: it proposes, a human approves, and it writes an
expected result only when a formula can compute it.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import openpyxl
import pytest

from projects.fintech.api.models.loan_math import _monthly_payment
from shared.agent.test_data_agent import PLANS, PROPOSED_BY, UNASSIGNED, TestDataAgent
from shared.dataprovider.excel_data_provider import ExcelDataProvider
from shared.guardrails.data_guard import DataGuard
from shared.guardrails.sheet_schemas import LOAN_SCHEMA, PRIOR_AUTH_SCHEMA

pytestmark = pytest.mark.unit

LOANS = "projects/fintech/api/data/loan_scenarios.xlsx"
AUTHS = "projects/healthcare_fhir/api/data/prior_auth_scenarios.xlsx"
TODAY = date(2026, 12, 9)


def _propose(name, path):
    approved = ExcelDataProvider.load(path)
    return approved, TestDataAgent(PLANS[name], today=TODAY).propose(approved)


def test_loan_proposals_use_the_formula_and_pass_dataguard():
    approved, p = _propose("loan", LOANS)
    assert p.rows and p.oracle_used
    # The only open item on a loan proposal is the risk rating, which is the analyst's call.
    assert {n.column for n in p.notes} == {"risk"}
    assert all(r["enabled"] is False and r["tier"] == "full" for r in p.rows)
    for row in p.rows:
        principal, rate = Decimal(str(row["loan_amount"])), Decimal(str(row["annual_rate_pct"]))
        assert row["expected_monthly_payment"] == _monthly_payment(principal, rate, int(row["term_months"]))


def test_prior_auth_decisions_are_never_invented():
    _, p = _propose("prior_auth", AUTHS)
    assert p.rows and not p.oracle_used
    assert all(r["expected_decision"] is None and r["expected_denial_reason"] is None for r in p.rows)
    blocked = {n.scenario_id for n in p.notes if n.column == "expected_decision"}
    assert blocked == {r["scenario_id"] for r in p.rows}   # every one waits for an analyst


def test_rows_already_covered_are_not_proposed_again():
    approved, p = _propose("prior_auth", AUTHS)
    assert p.skipped_duplicates == len({(r["procedure_code"], r["diagnosis_code"], r["insurance_plan"]) for r in approved})


def test_proposals_are_marked_unapproved_with_new_ids():
    approved, p = _propose("loan", LOANS)
    existing = {r["scenario_id"] for r in approved}
    for row in p.rows:
        assert row["origin"] == PROPOSED_BY and row["owner"] == UNASSIGNED
        assert row["scenario_id"] not in existing and row["created_date"] == "2026-12-09"


def test_proposing_twice_proposes_nothing_new():
    approved, p = _propose("loan", LOANS)
    again = TestDataAgent(PLANS["loan"], today=TODAY).propose(approved + p.rows)
    assert again.rows == [] and again.skipped_duplicates == len(p.rows)


def test_unapproved_rows_cannot_join_the_approved_sheet():
    approved, p = _propose("loan", LOANS)
    issues = DataGuard(LOAN_SCHEMA).validate(approved + p.rows)
    flagged = {i.scenario_id for i in issues if "not yet approved" in i.message}
    assert flagged == {r["scenario_id"] for r in p.rows}


def test_once_a_human_takes_over_the_row_is_valid():
    approved, p = _propose("loan", LOANS)
    reviewed = [dict(r, owner="Neil Marshall", origin="Synthetic. Boundary case reviewed", risk="medium")
                for r in p.rows]
    assert DataGuard(LOAN_SCHEMA).validate(approved + reviewed) == []


def test_write_creates_a_new_workbook_and_never_touches_the_approved_sheet(tmp_path):
    before = open(LOANS, "rb").read()
    approved, p = _propose("loan", LOANS)
    out = TestDataAgent(PLANS["loan"], today=TODAY).write(p, tmp_path / "loan_scenarios.proposed.xlsx")
    assert open(LOANS, "rb").read() == before
    wb = openpyxl.load_workbook(out)
    assert wb.sheetnames == ["proposed", "dataguard_notes"]
    assert wb["proposed"].max_row == len(p.rows) + 1


def test_prior_auth_notes_are_written_for_the_analyst(tmp_path):
    _, p = _propose("prior_auth", AUTHS)
    out = TestDataAgent(PLANS["prior_auth"], today=TODAY).write(p, tmp_path / "auth.proposed.xlsx")
    notes = openpyxl.load_workbook(out)["dataguard_notes"]
    assert notes.max_row == len(p.notes) + 1 and len(p.notes) >= len(p.rows)


def test_committed_sheets_still_pass_with_the_approval_rule():
    assert DataGuard(LOAN_SCHEMA).load(LOANS) and DataGuard(PRIOR_AUTH_SCHEMA).load(AUTHS)
