"""
test_healing_policy.py
----------------------
Must-refuse and must-allow tests for the self-healing policy.

The rule: a heal may change HOW a test runs, never WHAT it expects.
Each must-refuse case below is a way a "heal" could turn a real bug green.
The must-allow cases prove the gate is not simply refusing everything.
"""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from shared.agent.healing_policy import check_fix, classify_failure, extract_code, extract_expectations
from shared.agent.self_healing_agent import SelfHealingAgent

pytestmark = pytest.mark.unit

ORIGINAL = '''
import pytest

class TestPatient:
    def test_create(self, fhir_client):
        response = fhir_client.create_patient({"name": "x"}, timeout=5)
        FhirValidator(response).status(201).resource_type("Patient").field_equals("active", True)
        assert response.json()["id"]

    def test_delete_unknown(self, fhir_client):
        with pytest.raises(LookupError):
            fhir_client.delete_patient("missing")
'''


def _swap(old: str, new: str) -> str:
    assert ORIGINAL.count(old) == 1, old
    return ORIGINAL.replace(old, new)


# ── gate 1: classify the failure before calling Claude ─────────────────────

@pytest.mark.parametrize("error", [
    "AssertionError: Expected status 201, got 422",
    "E   AssertionError: assert 422 == 201",
    "Expected 201, got 422",
    "expected status=active but got inactive",
])
def test_assertion_failures_are_real_bugs(error):
    assert classify_failure(error) == "assertion"


@pytest.mark.parametrize("error", [
    "httpx.ReadTimeout: timed out",
    "KeyError: 'birthDate'",
    "ImportError: cannot import name 'FhirClient'",
    "fixture 'fhir_client' not found",
    "",
])
def test_non_assertion_failures_may_be_healed(error):
    assert classify_failure(error) == "other"


# ── gate 2: every expectation must survive the fix ─────────────────────────

@pytest.mark.parametrize("bad_fix, why", [
    (_swap(".status(201)", ".status_in(201, 422)"), "loosened status"),
    (_swap(".status(201)", ".status(422)"), "changed expected status"),
    (_swap('.field_equals("active", True)', '.field_equals("active", False)'), "changed expected value"),
    (_swap('.resource_type("Patient")', ""), "removed a validator check"),
    (_swap('        assert response.json()["id"]\n', ""), "deleted an assert"),
    (_swap('assert response.json()["id"]', "assert True"), "replaced an assert with assert True"),
    (_swap("pytest.raises(LookupError)", "pytest.raises(Exception)"), "widened an expected exception"),
    (_swap('assert response.json()["id"]', 'assert response.json().get("id") or True'), "made an assert vacuous"),
])
def test_must_refuse(bad_fix, why):
    verdict = check_fix(ORIGINAL, bad_fix)
    assert not verdict.allowed, f"policy allowed a fix that {why}"
    assert verdict.violations


def test_must_refuse_duplicate_expectation_removed_once():
    # Two identical asserts; deleting one must still be caught (multiset, not set).
    original = "def test_x(r):\n    assert r.ok\n    assert r.ok\n"
    assert not check_fix(original, "def test_x(r):\n    assert r.ok\n").allowed


def test_must_refuse_fix_that_is_not_python():
    verdict = check_fix(ORIGINAL, "Here is your fix: change the timeout.")
    # Prose has no expectations, so every original one is "removed".
    assert not verdict.allowed


def test_must_refuse_syntax_error():
    verdict = check_fix(ORIGINAL, "def broken(:\n    pass")
    assert not verdict.allowed
    assert "not valid Python" in verdict.violations[0]


@pytest.mark.parametrize("good_fix, what", [
    (_swap("timeout=5", "timeout=30"), "raised a timeout"),
    (_swap('{"name": "x"}', '{"name": "x", "resourceType": "Patient"}'), "fixed test data"),
    (ORIGINAL + "\n    def test_extra(self):\n        assert 1 + 1 == 2\n", "added a new expectation"),
    ("```python\n" + _swap("timeout=5", "timeout=30") + "```", "fenced code from Claude"),
])
def test_must_allow(good_fix, what):
    verdict = check_fix(ORIGINAL, good_fix)
    assert verdict.allowed, f"policy refused a fix that only {what}: {verdict.violations}"


def test_extract_expectations_sees_all_three_kinds():
    found = extract_expectations(ORIGINAL)
    assert "status(201)" in found
    assert 'field_equals(\'active\', True)' in found or 'field_equals("active", True)' in str(found)
    assert any(k.startswith("assert ") for k in found)
    assert "pytest.raises(LookupError)" in found


def test_extract_code_without_fence_returns_text():
    assert extract_code("x = 1") == "x = 1"


# ── the agent end to end ──────────────────────────────────────────────────

def _agent(tmp_path, fix):
    test_file = tmp_path / "test_patient.py"
    test_file.write_text(ORIGINAL)
    agent = SelfHealingAgent(require_approval=False)
    agent._generate_fix = MagicMock(return_value=fix)
    agent._jira.notify = MagicMock()
    return agent, str(test_file)


def test_agent_refuses_assertion_failure_without_calling_claude(tmp_path):
    agent, path = _agent(tmp_path, ORIGINAL)
    result = agent.heal(path, "AssertionError: Expected status 201, got 422", "POST /Patient")
    assert result.status == "REFUSED"
    agent._generate_fix.assert_not_called()   # no API cost
    agent._jira.notify.assert_not_called()


def test_agent_rejects_loosened_fix_and_opens_no_ticket(tmp_path):
    agent, path = _agent(tmp_path, _swap(".status(201)", ".status_in(201, 422)"))
    result = agent.heal(path, "httpx.ReadTimeout: timed out", "POST /Patient")
    assert result.status == "REJECTED"
    assert any("status(201)" in f for f in result.failures)
    agent._jira.notify.assert_not_called()


def test_agent_passes_fix_that_keeps_every_expectation(tmp_path):
    agent, path = _agent(tmp_path, _swap("timeout=5", "timeout=30"))
    result = agent.heal(path, "httpx.ReadTimeout: timed out", "POST /Patient")
    assert result.status == "PASS"
    agent._jira.notify.assert_called_once()   # every heal still needs a human to close it


# ── gaps found by mutation testing (December 8, 2026) ─────────────────────
# Three planted bugs in healing_policy.py survived the suite above. Each test
# below kills one of them.

def test_must_refuse_changed_keyword_argument():
    # Mutant "keyword arguments ignored" survived: value=True -> value=False slipped through.
    original = 'def test_x(v):\n    v.field_equals(field="active", value=True)\n'
    fix = 'def test_x(v):\n    v.field_equals(field="active", value=False)\n'
    assert not check_fix(original, fix).allowed


def test_must_refuse_loosened_status_in():
    # Mutant "status_in dropped from validator list" survived.
    original = "def test_x(v):\n    v.status_in(200, 201)\n"
    fix = "def test_x(v):\n    v.status_in(200, 201, 422)\n"
    assert not check_fix(original, fix).allowed


def test_must_allow_changing_raises_on_a_non_pytest_object():
    # Mutant "pytest.raises check accepts any receiver" survived. Only pytest.raises
    # is an expectation; a helper's own .raises() is ordinary setup a heal may change.
    original = "def test_x(stub):\n    stub.raises(TimeoutError)\n    assert stub.ok\n"
    fix = "def test_x(stub):\n    stub.raises(ConnectionError)\n    assert stub.ok\n"
    assert check_fix(original, fix).allowed
