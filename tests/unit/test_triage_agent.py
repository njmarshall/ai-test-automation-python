"""
test_triage_agent.py
--------------------
Unit tests for the Triage Agent. Failure messages below are copied from a
real run of the live-API suite on a machine with no internet access
(December 2, 2026), plus a genuine assertion failure for contrast.
"""

from __future__ import annotations

import textwrap

import pytest

from shared.agent.triage_agent import (
    HEALABLE,
    Category,
    Failure,
    TriageAgent,
    _nodeid,
    load_junit,
    main,
    normalise,
)

pytestmark = pytest.mark.unit

PROXY = "httpx.ProxyError: 403 host is not on the allow list"
PROXY_SETUP = 'failed on setup with "httpx.ProxyError: 403 host is not on the allow list"'
NO_KEY = "OSError: ANTHROPIC_API_KEY not set. Export it before running evaluations."
NO_BROWSER = ('failed on setup with "playwright._impl._errors.Error: BrowserType.launch: '
              'Executable doesn\'t exist at /home/u/.cache/ms-playwright/chromium-1/chrome"')
STATUS_ZERO = "AssertionError: POST /Patient failed with 0\nassert 0 == 201"
STATUS_ZERO_BARE = "AssertionError: assert 0 == 201"
REAL_BUG = "AssertionError: Expected status 201, got 422"
# Copied from the CI log of December 2, 2026 (deepeval job).
INVALID_KEY = ("anthropic.AuthenticationError: Error code: 401 - {'type': 'error', 'error': "
               "{'type': 'authentication_error', 'message': 'invalid x-api-key'}, "
               "'request_id': 'req_011ChdyrFYh7T2c35KmvC4Ns'}")


def _f(message, name="test_x", detail=""):
    return Failure(f"tests/test_mod.py::TestA::{name}", "failure", message, detail)


def _agent(**kw):
    kw.setdefault("flaky_tests", set())
    return TriageAgent(**kw)


@pytest.mark.parametrize("message, expected, rule", [
    (PROXY, Category.ENVIRONMENT, "proxy_or_network"),
    (PROXY_SETUP, Category.ENVIRONMENT, "proxy_or_network"),
    ("httpx.ConnectError: [Errno 111] Connection refused", Category.ENVIRONMENT, "proxy_or_network"),
    (NO_KEY, Category.MISSING_CONFIG, "missing_secret"),
    (NO_BROWSER, Category.TOOLING, "missing_tooling"),
    ("ModuleNotFoundError: No module named 'hypothesis'", Category.TOOLING, "missing_tooling"),
    ("httpx.ReadTimeout: timed out", Category.TIMING, "timeout"),
    ("PollingTimeoutError: payment p1 SUCCEEDED not reached in 5.0s", Category.TIMING, "timeout"),
    ("KeyError: 'birthDate'", Category.SCHEMA_DRIFT, "schema_drift"),
    ("pydantic_core._pydantic_core.ValidationError: 1 validation error", Category.SCHEMA_DRIFT, "schema_drift"),
    (REAL_BUG, Category.REAL_BUG, "assertion"),
    ("AssertionError: assert 422 == 201", Category.REAL_BUG, "assertion"),
])
def test_rules(message, expected, rule):
    d = _agent().diagnose(_f(message))
    assert d.category is expected
    assert d.source == rule
    assert d.evidence


@pytest.mark.parametrize("message", [STATUS_ZERO, STATUS_ZERO_BARE])
def test_status_zero_assertion_is_environment_not_a_real_bug(message):
    # Found in real data: the harness got no response, recorded status 0,
    # and asserted 0 == 201. Status 0 means "no response", never "the API said no".
    d = _agent().diagnose(_f(message))
    assert d.category is Category.ENVIRONMENT
    assert d.source == "no_http_response"


def test_a_real_status_assertion_is_still_a_real_bug():
    assert _agent().diagnose(_f("AssertionError: assert 500 == 201")).category is Category.REAL_BUG


def test_run_level_cause_beats_the_flaky_registry():
    agent = _agent(flaky_tests={"test_x"})
    assert agent.diagnose(_f(PROXY)).category is Category.ENVIRONMENT
    assert agent.diagnose(_f(NO_KEY)).category is Category.MISSING_CONFIG


def test_flaky_registry_applies_to_test_level_failures():
    agent = _agent(flaky_tests={"test_x"})
    d = agent.diagnose(_f("AssertionError: patient still readable after DELETE"))
    assert d.category is Category.KNOWN_FLAKY


def test_only_timing_and_schema_drift_are_healable():
    assert HEALABLE == {Category.TIMING, Category.SCHEMA_DRIFT}
    assert not _agent().diagnose(_f(REAL_BUG)).healable
    assert _agent().diagnose(_f("httpx.ReadTimeout: timed out")).healable


class FakeModel:
    def __init__(self, label):
        self.label, self.seen = label, []

    def classify(self, scrubbed_message, allowed):
        self.seen.append((scrubbed_message, list(allowed)))
        return self.label


def test_model_is_consulted_only_when_no_rule_matches():
    model = FakeModel("environment")
    agent = _agent(model=model)
    agent.diagnose(_f(PROXY))
    assert model.seen == []
    d = agent.diagnose(_f("RuntimeError: something odd"))
    assert d.category is Category.ENVIRONMENT and d.source == "model"
    assert len(model.seen) == 1


def test_model_cannot_invent_a_category_or_claim_known_flaky():
    assert _agent(model=FakeModel("cosmic_rays")).diagnose(_f("RuntimeError: odd")).category is Category.UNKNOWN
    assert _agent(model=FakeModel("known_flaky")).diagnose(_f("RuntimeError: odd")).category is Category.UNKNOWN
    allowed = FakeModel("unknown")
    _agent(model=allowed).diagnose(_f("RuntimeError: odd"))
    assert "known_flaky" not in allowed.seen[0][1]


def test_message_is_phi_scrubbed_before_the_model_sees_it():
    model = FakeModel("unknown")
    _agent(model=model).diagnose(_f("RuntimeError: patient SSN 123-45-6789 rejected"))
    assert "123-45-6789" not in model.seen[0][0]


def test_without_a_model_unexplained_failures_are_unknown():
    d = _agent().diagnose(_f("RuntimeError: something odd"))
    assert d.category is Category.UNKNOWN and d.source == "none"


def test_normalise_groups_one_root_cause():
    assert normalise(PROXY) == normalise(PROXY_SETUP)
    assert normalise("timed out after 5s") == normalise("timed out after 30s")
    assert normalise("KeyError: 'a'") == normalise("KeyError: 'b'")


def test_report_groups_counts_and_routes():
    agent = _agent()
    failures = [_f(PROXY, f"t{i}") for i in range(90)] + [_f(PROXY_SETUP, "s1"), _f(NO_KEY, "k1"),
                                                        _f(STATUS_ZERO, "p1"), _f(REAL_BUG, "b1")]
    report = agent.triage(failures)
    assert report.counts()[Category.ENVIRONMENT] == 92
    assert len(report.real_bugs) == 1
    biggest = next(iter(report.groups().values()))
    assert len(biggest) == 91  # 90 in test bodies + 1 in setup: one root cause
    md = report.to_markdown()
    assert "94 failures" in md and "| environment | 92 |" in md and "never healed" in md


def test_empty_report():
    assert "No failures" in _agent().triage([]).to_markdown()


def test_nodeid_is_pasteable_into_pytest():
    assert _nodeid("projects.fintech.api.tests.test_market.TestQuotes", "test_x") == \
        "projects/fintech/api/tests/test_market.py::TestQuotes::test_x"
    assert _nodeid("tests.integration.test_journey", "test_y") == "tests/integration/test_journey.py::test_y"
    assert _nodeid("", "test_z") == "test_z"


@pytest.fixture
def junit(tmp_path):
    path = tmp_path / "report.xml"
    path.write_text(textwrap.dedent(f"""\
        <testsuites><testsuite name="pytest">
          <testcase classname="projects.fhir.tests.test_patient.TestPatient" name="test_read"><failure message="{PROXY}">trace</failure></testcase>
          <testcase classname="tests.perf.test_baseline.TestPerf" name="test_create"><failure message="AssertionError: assert 0 == 201">trace</failure></testcase>
          <testcase classname="tests.unit.test_ok" name="test_passes"/>
          <testcase classname="projects.pay.tests.test_refunds.TestRefunds" name="test_full"><error message="failed on setup with &quot;{NO_KEY}&quot;">trace</error></testcase>
        </testsuite></testsuites>"""))
    return path


def test_load_junit_reads_failures_and_errors_only(junit):
    failures = load_junit([junit])
    assert [f.kind for f in failures] == ["failure", "failure", "error"]
    assert failures[0].nodeid == "projects/fhir/tests/test_patient.py::TestPatient::test_read"


def test_end_to_end_no_false_real_bugs(junit):
    report = _agent().triage(load_junit([junit]))
    assert report.real_bugs == []
    assert report.counts()[Category.ENVIRONMENT] == 2
    assert report.counts()[Category.MISSING_CONFIG] == 1


def test_cli(junit, capsys):
    assert main([]) == 2
    assert main([str(junit)]) == 0
    assert "3 failures" in capsys.readouterr().out


def test_invalid_api_key_is_config_not_known_flaky():
    # December 2 CI failure: this test is in the flaky registry, and the agent
    # reported "known_flaky", which hid an invalid secret.
    agent = _agent(flaky_tests={"test_ai_generated_tests_are_relevant"})
    d = agent.diagnose(_f(INVALID_KEY, "test_ai_generated_tests_are_relevant"))
    assert d.category is Category.MISSING_CONFIG
    assert d.source == "invalid_credentials"


def test_a_bare_401_from_the_api_under_test_is_still_a_real_bug():
    assert _agent().diagnose(_f("AssertionError: assert 401 == 200")).category is Category.REAL_BUG
