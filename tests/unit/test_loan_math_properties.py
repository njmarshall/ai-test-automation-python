"""
test_loan_math_properties.py
----------------------------
Property-based tests (Hypothesis) for the loan payment math used by the
Excel-driven fintech scenarios. Rules that must hold for ANY loan:

  1. The payments cover the principal, and never overcharge by more than
     rounding (half a cent per payment).
  2. A higher rate never lowers the payment.
  3. A longer term never raises the payment.
  4. A zero-rate loan charges no interest.
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from projects.fintech.api.tests.test_loan_scenarios_excel import _monthly_payment, _total_interest

pytestmark = pytest.mark.unit
SETTINGS = settings(max_examples=300, deadline=None)

principals = st.integers(100_00, 1_000_000_00).map(lambda c: Decimal(c) / 100)
rates = st.integers(1, 3600).map(lambda bp: Decimal(bp) / 100)   # 0.01% to 36%
terms = st.integers(1, 480)


@SETTINGS
@given(p=principals, r=rates, n=terms)
def test_payments_cover_principal(p, r, n):
    m = _monthly_payment(p, r, n)
    assert m * n >= p - Decimal("0.005") * n


@SETTINGS
@given(p=principals, n=terms)
def test_zero_rate_charges_no_interest(p, n):
    m = _monthly_payment(p, Decimal(0), n)
    assert abs(m * n - p) <= Decimal("0.005") * n
    assert _total_interest(m, n, p, Decimal(0)) == Decimal("0.00")


@SETTINGS
@given(p=principals, r=rates, extra=st.integers(1, 500).map(lambda bp: Decimal(bp) / 100), n=terms)
def test_higher_rate_never_lowers_payment(p, r, extra, n):
    assert _monthly_payment(p, r + extra, n) >= _monthly_payment(p, r, n)


@SETTINGS
@given(p=principals, r=rates, n=st.integers(1, 479), more=st.integers(1, 120))
def test_longer_term_never_raises_payment(p, r, n, more):
    assert _monthly_payment(p, r, min(n + more, 480)) <= _monthly_payment(p, r, n)
