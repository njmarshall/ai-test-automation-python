"""
sheet_schemas.py
----------------
DataGuard schemas for the analyst-owned scenario sheets.

Each schema is the contract between the analyst who owns a sheet and the
engineer who owns the tests: which columns exist, what a valid value
looks like, and which rules tie columns together.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Dict, Optional

from projects.fintech.api.models.loan_math import CENT, _monthly_payment, _total_interest
from shared.guardrails.data_guard import (
    PROVENANCE,
    SELECTION,
    Column,
    SheetSchema,
    _blank,
    human_approved,
    reviewed_after_created,
    to_decimal,
)

# ── fintech: loan scenarios ────────────────────────────────────────────────


def _loan_inputs(row: Dict[str, Any]):
    return to_decimal(row["loan_amount"]), to_decimal(row["annual_rate_pct"]), int(to_decimal(row["term_months"]))


def payment_matches_formula(row: Dict[str, Any]) -> Optional[str]:
    principal, rate, term = _loan_inputs(row)
    expected = to_decimal(row["expected_monthly_payment"]).quantize(CENT)
    actual = _monthly_payment(principal, rate, term)
    if expected != actual:
        return (f"expected_monthly_payment is {expected}, but the amortisation formula "
                f"(Decimal, ROUND_HALF_UP to the cent) gives {actual}. Use {actual}.")
    return None


def interest_matches_formula(row: Dict[str, Any]) -> Optional[str]:
    principal, rate, term = _loan_inputs(row)
    expected = to_decimal(row["expected_total_interest"]).quantize(CENT)
    actual = _total_interest(_monthly_payment(principal, rate, term), term, principal, rate)
    if expected != actual:
        return f"expected_total_interest is {expected}, but the formula gives {actual}. Use {actual}."
    return None


LOAN_SCHEMA = SheetSchema(
    name="loan_scenarios.xlsx",
    columns=(
        Column("scenario_id", pattern=r"LOAN-\d{3}", hint="an id like LOAN-008"),
        Column("scenario_label", hint="a short description"),
        Column("loan_amount", "decimal", minimum=Decimal("100"), maximum=Decimal("10000000"),
               hint="dollars between 100 and 10,000,000"),
        Column("term_months", "int", minimum=Decimal(1), maximum=Decimal(480), hint="1 to 480 months"),
        Column("annual_rate_pct", "decimal", minimum=Decimal(0), maximum=Decimal(100),
               hint="a percentage such as 8.5 (not 0.085)"),
        Column("expected_monthly_payment", "decimal", minimum=Decimal("0.01"), hint="dollars and cents"),
        Column("expected_total_interest", "decimal", minimum=Decimal(0), hint="dollars and cents"),
        Column("notes", required=False),
        *SELECTION,
        *PROVENANCE,
    ),
    row_rules=(payment_matches_formula, interest_matches_formula, reviewed_after_created, human_approved),
)

# ── healthcare: prior authorization scenarios ──────────────────────────────


def denial_reason_matches_decision(row: Dict[str, Any]) -> Optional[str]:
    decision = str(row["expected_decision"]).strip()
    has_reason = not _blank(row.get("expected_denial_reason"))
    if decision == "DENIED" and not has_reason:
        return "a DENIED row needs expected_denial_reason; a denial without a reason breaks the notification policy"
    if decision == "APPROVED" and has_reason:
        return "an APPROVED row must leave expected_denial_reason empty"
    return None


PRIOR_AUTH_SCHEMA = SheetSchema(
    name="prior_auth_scenarios.xlsx",
    columns=(
        Column("scenario_id", pattern=r"AUTH-\d{3}", hint="an id like AUTH-009"),
        Column("scenario_label", hint="a short description"),
        Column("procedure_code", pattern=r"\d{5}|\d{4}T", hint="a CPT code: 5 digits, or 4 digits and T"),
        Column("procedure_description"),
        Column("diagnosis_code", pattern=r"[A-TV-Z]\d{2}(\.[0-9A-Z]{1,4})?",
               hint="an ICD-10 code such as M54.5"),
        Column("diagnosis_description"),
        Column("insurance_plan"),
        Column("expected_decision", "enum", choices=("APPROVED", "DENIED", "PENDING")),
        Column("expected_denial_reason", required=False),
        Column("notes", required=False),
        *SELECTION,
        *PROVENANCE,
    ),
    row_rules=(denial_reason_matches_decision, reviewed_after_created, human_approved),
)
