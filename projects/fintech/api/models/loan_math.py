"""
loan_math.py
------------
Loan amortisation in Decimal with an explicit ROUND_HALF_UP policy, quantized
to the cent. Shared by the Excel-driven loan tests, the property-based tests
and DataGuard (which rechecks every expected value in the analyst's sheet).

Moved here from test_loan_scenarios_excel.py on December 9, 2026 so the
formula has one home instead of living inside a test file.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")


def _money(value) -> Decimal:
    """Convert a sheet cell to Decimal via str() so float noise never enters."""
    return Decimal(str(value))


def _monthly_payment(principal: Decimal, annual_rate_pct: Decimal, term_months: int) -> Decimal:
    """
    Standard amortisation formula, computed in Decimal and quantized to
    the cent with ROUND_HALF_UP (banker's rounding is NOT used for
    customer-facing payments).

        M = P * r * (1+r)^n / ((1+r)^n - 1)

    For zero-interest loans the formula collapses to P / n.
    """
    if annual_rate_pct == 0:
        return (principal / term_months).quantize(CENT, rounding=ROUND_HALF_UP)
    r = annual_rate_pct / Decimal(100) / Decimal(12)
    n = term_months
    growth = (1 + r) ** n
    m = principal * r * growth / (growth - 1)
    return m.quantize(CENT, rounding=ROUND_HALF_UP)


def _total_interest(monthly: Decimal, term_months: int, principal: Decimal, annual_rate_pct: Decimal) -> Decimal:
    if annual_rate_pct == 0:
        return Decimal("0.00")
    return (monthly * term_months - principal).quantize(CENT, rounding=ROUND_HALF_UP)
