"""
test_performance_baseline.py
-----------------------------
Performance baseline tests for the FHIR Patient API.
Uses FhirPerformanceChecker directly — no conftest fixtures
that make HTTP calls during collection.

These tests call the public HAPI FHIR server, so their CI job is
non-blocking. The SLA defaults need no HTTP and are checked in
tests/unit/test_fhir_performance_checker.py, in the blocking gate.
"""

from __future__ import annotations

import pytest

from shared.performance.fhir_load_test import FhirPerformanceChecker, FhirSLA, PerformanceResult


@pytest.fixture
def report_latency(capsys):
    """Print the result, plus a GitHub warning when it is over its limit or got no response."""
    def _report(result: PerformanceResult) -> None:
        print(f"\n{result.summary()}")
        if not result.passed_sla:
            # Not captured, and on its own line: GitHub reads commands only at the start of a line.
            with capsys.disabled():
                print(f"\n{result.github_warning()}", flush=True)
    return _report


@pytest.mark.healthcare
@pytest.mark.performance
class TestFhirPerformanceBaseline:
    """Performance baseline tests for FHIR Patient API."""

    def test_create_patient_within_sla(self, report_latency) -> None:
        """POST /Patient must respond within 4000ms."""
        checker = FhirPerformanceChecker(sla=FhirSLA(create_ms=4000))
        result  = checker.measure_create_patient()

        report_latency(result)
        assert result.got_response, f"No HTTP response from POST /Patient: {result.error}"
        assert result.status_code == 201, (
            f"POST /Patient failed with {result.status_code}"
        )
        assert result.passed_sla, (
            f"PERFORMANCE REGRESSION: POST /Patient took "
            f"{result.duration_ms:.0f}ms — exceeds {result.sla_limit_ms}ms SLA."
        )

    def test_read_patient_within_sla(self, report_latency) -> None:
        """GET /Patient/{id} must respond within 2000ms."""
        # First create a patient to read
        creator = FhirPerformanceChecker()
        create_result = creator.measure_create_patient()
        if not create_result.got_response:   # a slow create fails this test only when it times out
            report_latency(create_result)
        assert create_result.got_response, f"No HTTP response from POST /Patient: {create_result.error}"
        assert create_result.status_code == 201

        # Read the patient just created; one create per run, not two.
        patient_id = create_result.resource_id
        assert patient_id, "POST /Patient returned 201 without a resource id"

        checker = FhirPerformanceChecker(sla=FhirSLA(read_ms=2000))
        result  = checker.measure_read_patient(patient_id)

        report_latency(result)
        assert result.got_response, f"No HTTP response from GET /Patient: {result.error}"
        assert result.status_code == 200
        assert result.passed_sla, (
            f"PERFORMANCE REGRESSION: GET /Patient took "
            f"{result.duration_ms:.0f}ms — exceeds {result.sla_limit_ms}ms SLA."
        )
