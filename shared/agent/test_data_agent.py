"""
test_data_agent.py
------------------
TestDataAgent: proposes new scenario rows for an analyst-owned sheet.
It proposes; a human approves. It never writes to the approved sheet.

The rule that makes it safe
---------------------------
The agent may propose INPUTS freely. It may write an EXPECTED RESULT only
when a computable oracle exists. A loan has one (the Decimal amortisation
formula), so the agent fills in the expected payment and interest. A prior
authorization decision has none, so the agent leaves the decision blank
for a clinical analyst. An agent that invents expected results produces
tests that pass by construction: the same failure as a self-healing agent
that edits assertions.

Flow
----
    approved sheet -> propose boundary and gap rows -> drop rows the sheet
    already covers -> DataGuard checks every proposal -> write a separate
    "proposed" workbook, one tab of proposals and one tab of DataGuard notes

Proposals here are deterministic boundary values (smallest and largest
amounts, shortest and longest terms, zero and maximum rates), so the
agent is fully testable offline. A model-backed proposer can be added
behind the same Proposer interface later; its rows would pass through
the same oracle rule and the same DataGuard check.

12-month plan: Phase C, TestDataAgent.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Protocol, Sequence

import openpyxl

from projects.fintech.api.models.loan_math import _monthly_payment, _total_interest
from shared.guardrails.data_guard import DataGuard, Issue, SheetSchema, human_approved, to_decimal
from shared.guardrails.sheet_schemas import LOAN_SCHEMA, PRIOR_AUTH_SCHEMA

PROPOSED_BY = "Proposed by TestDataAgent. Needs analyst approval"
UNASSIGNED = "UNASSIGNED"


class Proposer(Protocol):
    def propose(self, approved: List[Dict[str, Any]]) -> List[Dict[str, Any]]: ...


@dataclass(frozen=True)
class SheetPlan:
    schema: SheetSchema
    proposer: Proposer
    input_columns: Sequence[str]                 # what makes a scenario distinct
    oracle: Optional[Callable[[Dict[str, Any]], Dict[str, Any]]]   # fills expected columns, or None
    expected_columns: Sequence[str]


@dataclass
class Proposal:
    rows: List[Dict[str, Any]]
    skipped_duplicates: int
    notes: List[Issue] = field(default_factory=list)
    oracle_used: bool = False


def _key(row: Dict[str, Any], columns: Sequence[str]) -> tuple:
    out = []
    for c in columns:
        v = row.get(c)
        try:
            out.append(to_decimal(v).normalize())
        except Exception:
            out.append(str(v).strip().upper() if v is not None else None)
    return tuple(out)


def _next_ids(approved: List[Dict[str, Any]], prefix: str, count: int) -> List[str]:
    used = [int(str(r.get("scenario_id", "")).split("-")[-1]) for r in approved
            if str(r.get("scenario_id", "")).startswith(prefix + "-")
            and str(r.get("scenario_id", "")).split("-")[-1].isdigit()]
    start = max(used, default=0) + 1
    return [f"{prefix}-{n:03d}" for n in range(start, start + count)]


# ── loans: boundary proposer + formula oracle ──────────────────────────────

class LoanBoundaryProposer:
    """Edges of each input range, holding the others at ordinary values."""

    CASES = [
        ("Smallest allowed principal", 100, 12, Decimal("8.5")),
        ("Largest allowed principal", 10_000_000, 360, Decimal("6.5")),
        ("Single-payment loan (1 month)", 5000, 1, Decimal("8.5")),
        ("Longest allowed term (480 months)", 250_000, 480, Decimal("6.0")),
        ("Tiny non-zero rate (0.01%)", 10_000, 36, Decimal("0.01")),
        ("Maximum allowed rate (100%)", 1000, 12, Decimal("100")),
        ("Zero rate, odd principal (rounding)", 1000, 7, Decimal("0")),
    ]

    def propose(self, approved: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        return [{"scenario_label": label, "loan_amount": amount, "term_months": term,
                 "annual_rate_pct": rate} for label, amount, term, rate in self.CASES]


def loan_oracle(row: Dict[str, Any]) -> Dict[str, Any]:
    principal, rate, term = to_decimal(row["loan_amount"]), to_decimal(row["annual_rate_pct"]), int(row["term_months"])
    payment = _monthly_payment(principal, rate, term)
    return {"expected_monthly_payment": payment,
            "expected_total_interest": _total_interest(payment, term, principal, rate)}


# ── prior auth: input proposer, NO oracle ─────────────────────────────────

class PriorAuthGapProposer:
    """Plan and procedure combinations the approved sheet does not cover yet."""

    def propose(self, approved: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        procedures = {(str(r["procedure_code"]), r["procedure_description"], r["diagnosis_code"],
                       r["diagnosis_description"]) for r in approved}
        plans = sorted({str(r["insurance_plan"]) for r in approved})
        rows = []
        for code, desc, dx, dx_desc in sorted(procedures):
            for plan in plans:
                rows.append({"scenario_label": f"{desc} under {plan}", "procedure_code": code,
                             "procedure_description": desc, "diagnosis_code": dx,
                             "diagnosis_description": dx_desc, "insurance_plan": plan})
        return rows


PLANS = {
    "loan": SheetPlan(LOAN_SCHEMA, LoanBoundaryProposer(),
                      ("loan_amount", "term_months", "annual_rate_pct"), loan_oracle,
                      ("expected_monthly_payment", "expected_total_interest")),
    "prior_auth": SheetPlan(PRIOR_AUTH_SCHEMA, PriorAuthGapProposer(),
                            ("procedure_code", "diagnosis_code", "insurance_plan"), None,
                            ("expected_decision", "expected_denial_reason")),
}


class TestDataAgent:
    __test__ = False  # not a pytest class

    def __init__(self, plan: SheetPlan, today: Optional[date] = None) -> None:
        self.plan = plan
        self.today = (today or date.today()).isoformat()

    def propose(self, approved: List[Dict[str, Any]]) -> Proposal:
        plan = self.plan
        covered = {_key(r, plan.input_columns) for r in approved}
        candidates, skipped = [], 0
        for row in plan.proposer.propose(approved):
            k = _key(row, plan.input_columns)
            if k in covered:
                skipped += 1
                continue
            covered.add(k)
            candidates.append(row)

        prefix = str(approved[0]["scenario_id"]).split("-")[0] if approved else "NEW"
        rows = []
        for sid, row in zip(_next_ids(approved, prefix, len(candidates)), candidates):
            full = {c.name: None for c in plan.schema.columns}
            full.update(row)
            full.update(scenario_id=sid, origin=PROPOSED_BY, owner=UNASSIGNED,
                        created_date=self.today, last_reviewed=self.today,
                        notes="Inputs proposed by TestDataAgent.",
                        # Off until a human approves; full tier; risk is the analyst's
                        # judgment, so it is left blank like any expected result.
                        enabled=False, tier="full", risk=None)
            if plan.oracle is not None:
                full.update(plan.oracle(full))     # computable: fill expected values
            else:
                for col in plan.expected_columns:  # no oracle: a human decides
                    full[col] = None
                full["notes"] = ("Inputs proposed by TestDataAgent. Expected result left blank: "
                                 "no formula can compute it, so a clinical analyst must decide.")
            rows.append(full)

        # DataGuard checks every proposal. Blank expected results are expected when
        # there is no oracle, so they are reported as notes, not hidden.
        # The human_approved rule is skipped here: proposals are unapproved by definition.
        proposal_schema = replace(plan.schema, row_rules=tuple(r for r in plan.schema.row_rules if r is not human_approved))
        notes = DataGuard(proposal_schema).validate(rows) if rows else []
        return Proposal(rows, skipped, notes, oracle_used=plan.oracle is not None)

    def write(self, proposal: Proposal, path: str | Path) -> Path:
        """Write proposals to a NEW workbook. The approved sheet is never touched."""
        path = Path(path)
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "proposed"
        columns = [c.name for c in self.plan.schema.columns]
        ws.append(columns)
        for row in proposal.rows:
            ws.append([float(v) if isinstance(v, Decimal) else v for v in (row.get(c) for c in columns)])
        notes = wb.create_sheet("dataguard_notes")
        notes.append(["row", "scenario_id", "column", "note"])
        for issue in proposal.notes:
            notes.append([issue.row, issue.scenario_id, issue.column, issue.message])
        path.parent.mkdir(parents=True, exist_ok=True)
        wb.save(path)
        return path
