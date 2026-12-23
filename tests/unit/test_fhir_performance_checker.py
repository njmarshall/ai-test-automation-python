"""
test_fhir_performance_checker.py
--------------------------------
Unit tests for FhirPerformanceChecker on localhost only.

The defect these pin down (found December 2, 2026 by the Triage Agent):
when no HTTP response arrived, the harness recorded status 0 and threw
the error away, so a blocked network surfaced as "assert 0 == 201".
"""

from __future__ import annotations

import socket

import httpx
import pytest
from fastapi import FastAPI

from shared.agent.triage_agent import Category, Failure, TriageAgent
from shared.http.local_sandbox import run_sandbox
from shared.performance.fhir_load_test import FhirPerformanceChecker, FhirSLA, PerformanceResult

pytestmark = pytest.mark.unit


def _dead_url() -> str:
    """A localhost port with nothing listening: a real 'connection refused'."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return f"http://127.0.0.1:{port}"


def _fhir_app() -> FastAPI:
    app = FastAPI()

    @app.post("/Patient", status_code=201)
    def create():
        return {"resourceType": "Patient", "id": "p1"}

    @app.get("/Patient/{pid}")
    def read(pid: str):
        return {"resourceType": "Patient", "id": pid}

    return app


class TestNoResponse:
    def test_connection_refused_is_recorded_as_no_response_with_the_cause(self):
        result = FhirPerformanceChecker(base_url=_dead_url()).measure_create_patient()
        assert result.status_code is None          # not 0
        assert not result.got_response
        assert "ConnectError" in result.error      # the real cause is kept
        assert not result.passed_sla
        assert "NO RESPONSE (ConnectError" in result.summary()

    def test_read_also_keeps_the_cause(self):
        result = FhirPerformanceChecker(base_url=_dead_url()).measure_read_patient("p1")
        assert result.status_code is None and "ConnectError" in result.error

    def test_summary_counts_measurements_with_no_response(self):
        checker = FhirPerformanceChecker(base_url=_dead_url())
        checker.measure_create_patient()
        assert "No response        : 1/1" in checker.summary()

    def test_a_bug_in_the_harness_is_not_swallowed(self, monkeypatch):
        # Before: `except Exception` turned any bug into status 0.
        def broken_post(*args, **kwargs):
            raise ValueError("bug in the harness, not a network problem")

        monkeypatch.setattr(httpx, "post", broken_post)
        with pytest.raises(ValueError, match="bug in the harness"):
            FhirPerformanceChecker(base_url="http://127.0.0.1:1").measure_create_patient()


class TestWithResponse:
    def test_create_and_read_against_a_local_server(self):
        with run_sandbox(_fhir_app()) as url:
            checker = FhirPerformanceChecker(base_url=url, sla=FhirSLA(create_ms=4000, read_ms=2000))
            created = checker.measure_create_patient()
            read = checker.measure_read_patient("p1")
        assert created.got_response and created.status_code == 201 and created.error is None
        assert read.status_code == 200 and read.passed_sla
        assert "HTTP 201" in created.summary()
        assert "No response        : 0/2" in checker.summary()

    def test_duration_is_never_negative(self):
        with run_sandbox(_fhir_app()) as url:
            result = FhirPerformanceChecker(base_url=url).measure_create_patient()
        assert result.duration_ms >= 0   # perf_counter is monotonic; time.time() can jump


def test_triage_now_sees_the_real_cause_without_the_status_zero_rule():
    # The failure message a CI run now produces when the network is blocked.
    result = FhirPerformanceChecker(base_url=_dead_url()).measure_create_patient()
    message = f"AssertionError: No HTTP response from POST /Patient: {result.error}"
    d = TriageAgent(flaky_tests=set()).diagnose(Failure("t.py::test_x", "failure", message))
    assert d.category is Category.ENVIRONMENT
    assert d.source == "proxy_or_network"   # root cause, not the status-0 fallback


def test_result_defaults_are_backward_compatible():
    r = PerformanceResult("GET /x", 10.0, 200, True, 2000)
    assert r.error is None and r.got_response


def test_create_returns_the_new_resource_id_so_read_needs_no_second_create():
    with run_sandbox(_fhir_app()) as url:
        result = FhirPerformanceChecker(base_url=url).measure_create_patient()
    assert result.resource_id == "p1"


def test_no_resource_id_without_a_response():
    assert FhirPerformanceChecker(base_url=_dead_url()).measure_create_patient().resource_id is None


def test_performance_sla_configuration():
    """The SLA defaults. No HTTP calls, so this stays in the blocking gate."""
    sla = FhirSLA()
    assert sla.create_ms == 4000
    assert sla.read_ms   == 2000
    assert sla.delete_ms == 2000
    assert sla.p95_ms    == 5000
    assert sla.error_rate_pct == 1.0


class TestGithubWarning:
    def test_has_the_measured_ms_and_the_limit(self):
        r = PerformanceResult("POST /Patient", 5123.4, 201, False, 4000)
        assert r.github_warning() == "::warning title=FHIR latency::POST /Patient took 5123 ms, limit 4000 ms"

    def test_no_response_keeps_the_cause_on_one_line(self):
        r = PerformanceResult("GET /Patient/{id}", 5001, None, False, 2000, error="ReadTimeout: 100%\nslow")
        assert r.github_warning() == (
            "::warning title=FHIR latency::GET /Patient/{id} took 5001 ms, limit 2000 ms "
            "(no response: ReadTimeout: 100%25%0Aslow)"
        )
