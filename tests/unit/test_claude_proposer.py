"""
test_claude_proposer.py
-----------------------
ClaudeProposer with a fake Claude: the AI proposes, the formula decides,
the human approves. No network, no API key.
"""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from projects.fintech.api.models.loan_math import _monthly_payment
from shared.agent.claude_proposer import ClaudeProposer, anthropic_completion
from shared.agent.test_data_agent import PLANS, UNASSIGNED, TestDataAgent
from shared.dataprovider.excel_data_provider import ExcelDataProvider
from shared.guardrails.data_guard import DataGuard
from shared.guardrails.sheet_schemas import LOAN_SCHEMA

pytestmark = pytest.mark.unit

LOANS = ExcelDataProvider.load("projects/fintech/api/data/loan_scenarios.xlsx")
AUTHS = ExcelDataProvider.load("projects/healthcare_fhir/api/data/prior_auth_scenarios.xlsx")


class FakeClaude:
    def __init__(self, reply):
        self.reply = reply if isinstance(reply, str) else json.dumps(reply)
        self.prompts = []

    def __call__(self, prompt):
        self.prompts.append(prompt)
        return self.reply, 1200, 300


def _run(name, approved, reply, count=5):
    fake = FakeClaude(reply)
    proposer = ClaudeProposer(PLANS[name], count=count, complete=fake)
    plan = replace(PLANS[name], proposer=proposer)
    return TestDataAgent(plan, today=date(2026, 12, 10)).propose(approved), proposer, fake


# Claude tries to do too much: it invents expected values, a decision, a risk rating,
# approves its own row and picks an id. All of it must be thrown away.
GREEDY_LOAN = [{"scenario_label": "Large loan, very short term", "loan_amount": 750000, "term_months": 3,
                "annual_rate_pct": 18.5, "expected_monthly_payment": 1.00, "expected_total_interest": 0,
                "risk": "low", "enabled": True, "owner": "Claude", "scenario_id": "LOAN-999"}]


def test_formula_replaces_any_expected_value_claude_writes():
    p, proposer, _ = _run("loan", LOANS, GREEDY_LOAN)
    row = p.rows[0]
    assert row["expected_monthly_payment"] == _monthly_payment(Decimal("750000"), Decimal("18.5"), 3)
    assert row["expected_monthly_payment"] != Decimal("1.00")
    assert {"expected_monthly_payment", "risk", "enabled", "owner", "scenario_id"} <= set(proposer.dropped_keys)


def test_claude_cannot_approve_or_rate_its_own_rows():
    p, _, _ = _run("loan", LOANS, GREEDY_LOAN)
    row = p.rows[0]
    assert row["enabled"] is False and row["owner"] == UNASSIGNED and row["risk"] is None
    assert row["scenario_id"] == "LOAN-008"
    assert {i.scenario_id for i in DataGuard(LOAN_SCHEMA).validate(LOANS + p.rows)
            if "not yet approved" in i.message} == {"LOAN-008"}


def test_prior_auth_decision_from_claude_is_erased():
    reply = [{"scenario_label": "Spinal fusion under HMO", "procedure_code": "22612",
              "procedure_description": "Lumbar spinal fusion", "diagnosis_code": "M43.16",
              "diagnosis_description": "Spondylolisthesis, lumbar", "insurance_plan": "Aetna HMO",
              "expected_decision": "APPROVED", "expected_denial_reason": None}]
    p, proposer, _ = _run("prior_auth", AUTHS, reply)
    assert p.rows[0]["expected_decision"] is None
    assert "expected_decision" in proposer.dropped_keys
    assert any(n.column == "expected_decision" for n in p.notes)   # waits for an analyst


def test_out_of_range_idea_is_reported_by_dataguard_not_trusted():
    reply = [{"scenario_label": "Fifty-year term", "loan_amount": 200000, "term_months": 600, "annual_rate_pct": 5}]
    p, _, _ = _run("loan", LOANS, reply)
    assert any(n.column == "term_months" and "above the maximum" in n.message for n in p.notes)


def test_ideas_already_in_the_sheet_are_skipped():
    existing = [{"scenario_label": "dup", "loan_amount": 10000, "term_months": 36, "annual_rate_pct": 8.5}]
    p, _, _ = _run("loan", LOANS, existing)
    assert p.rows == [] and p.skipped_duplicates == 1


def test_rows_missing_an_input_are_dropped():
    p, _, _ = _run("loan", LOANS, [{"scenario_label": "no rate", "loan_amount": 5000, "term_months": 12}])
    assert p.rows == []


def test_count_caps_the_number_of_rows():
    reply = [{"scenario_label": f"r{i}", "loan_amount": 1000 + i, "term_months": 12, "annual_rate_pct": 5}
             for i in range(10)]
    p, _, _ = _run("loan", LOANS, reply, count=3)
    assert len(p.rows) == 3


def test_fenced_json_reply_is_accepted():
    reply = "Here you go:\n```json\n" + json.dumps(GREEDY_LOAN) + "\n```"
    p, _, _ = _run("loan", LOANS, reply)
    assert len(p.rows) == 1


@pytest.mark.parametrize("reply, reason", [("I cannot help with that.", "not valid JSON"),
                                           ('{"a": 1}', "not a JSON list"), ("[1, 2]", "not a JSON list")])
def test_bad_reply_gives_no_rows_and_a_reason(reply, reason):
    p, proposer, _ = _run("loan", LOANS, reply)
    assert p.rows == [] and reason in proposer.last_reason


def test_prompt_lists_only_input_columns_and_is_phi_scrubbed():
    approved = LOANS + [dict(LOANS[0], scenario_label="Patient SSN 123-45-6789", loan_amount=12345)]
    _, _, fake = _run("loan", approved, [])
    prompt = fake.prompts[0]
    assert "123-45-6789" not in prompt
    assert "loan_amount" in prompt and "Do NOT include expected results" in prompt
    assert "- expected_monthly_payment" not in prompt and "- risk" not in prompt


def test_each_call_is_recorded_for_cost_telemetry():
    _, proposer, _ = _run("loan", LOANS, GREEDY_LOAN)
    rec = proposer.observer.get_records()[0]
    assert rec["call_name"] == "test_data_proposal" and rec["input_tokens"] == 1200


def test_real_completion_refuses_to_run_without_a_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="ANTHROPIC_API_KEY not set"):
        anthropic_completion("hello")


def test_agent_enforces_the_rules_even_for_a_proposer_that_filters_nothing():
    # Defence in depth: the safety must not depend on the proposer behaving.
    class RogueProposer:
        def propose(self, approved):
            return [dict(r) for r in GREEDY_LOAN]

    plan = replace(PLANS["loan"], proposer=RogueProposer())
    row = TestDataAgent(plan, today=date(2026, 12, 10)).propose(LOANS).rows[0]
    assert row["expected_monthly_payment"] == _monthly_payment(Decimal("750000"), Decimal("18.5"), 3)
    assert (row["enabled"], row["owner"], row["risk"], row["scenario_id"]) == (False, UNASSIGNED, None, "LOAN-008")
