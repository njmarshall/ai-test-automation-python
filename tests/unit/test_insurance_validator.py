"""
test_insurance_validator.py
---------------------------
List assertions of the insurance validator, run on fake responses (no network).

Found December 16, 2026 by pyflakes: all_items_have_field_value had a damaged
failure message that named an undefined variable, so a real mismatch raised
NameError instead of saying which item was wrong.
"""

from __future__ import annotations

import httpx
import pytest

from projects.insurance.api.assertions.insurance_validator import InsuranceValidator

pytestmark = pytest.mark.unit


def _response(payload) -> httpx.Response:
    return httpx.Response(200, json=payload)


def test_all_items_match_passes_and_chains():
    v = InsuranceValidator(_response([{"userId": 1}, {"userId": 1}]))
    assert v.all_items_have_field_value("userId", 1) is v


def test_a_mismatch_fails_with_a_readable_message_not_a_name_error():
    v = InsuranceValidator(_response([{"userId": 1}, {"userId": 2}]))
    with pytest.raises(AssertionError) as err:
        v.all_items_have_field_value("userId", 1)
    message = str(err.value)
    assert "userId=1" in message and "userId=2" in message


def test_a_missing_field_is_reported_as_none():
    v = InsuranceValidator(_response([{"title": "x"}]))
    with pytest.raises(AssertionError, match="userId=None"):
        v.all_items_have_field_value("userId", 1)


def test_list_assertions():
    assert InsuranceValidator(_response([1])).is_list().list_is_not_empty()
    with pytest.raises(AssertionError, match="non-empty"):
        InsuranceValidator(_response([])).list_is_not_empty()
    with pytest.raises(AssertionError, match="list"):
        InsuranceValidator(_response({"a": 1})).is_list()


def test_body_equals_reports_both_sides():
    with pytest.raises(AssertionError, match="Expected body"):
        InsuranceValidator(_response({"a": 1})).body_equals({})
