"""
fhir_load_test.py
-----------------
Pytest-safe performance baseline for the FHIR Patient API.

Deliberately has no dependency on `locust` — importing locust
monkey-patches socket/select/threading process-wide via gevent,
which hangs pytest collection. The Locust load test definitions
live in fhir_locustfile.py instead.

What is performance testing?
-----------------------------
Your existing tests validate correctness:
  "Does POST /Patient return 201 with the right fields?"

Performance tests validate behavior under load:
  "Does POST /Patient return 201 within 3 seconds
   when 10 users hit it simultaneously?"

The difference matters in healthcare:
  A FHIR API that works correctly for 1 user may degrade
  or fail entirely under realistic clinical load.
  Catching this in CI prevents production surprises.

Real-world context
------------------
At Indeed, background pipelines that worked fine in isolation
degraded significantly under concurrent load. Per-stage timing
and load baselines caught regressions before they reached users.

Usage
-----
    # Run Locust web UI or headless load test
    # (see fhir_locustfile.py for the Locust user definitions)
    locust -f shared/performance/fhir_locustfile.py \
        --headless \
        --users 10 \
        --spawn-rate 2 \
        --run-time 30s \
        --host https://hapi.fhir.org/baseR4

    # Run pytest performance assertions
    pytest tests/performance/ -v

SLA Thresholds (FHIR R4 HAPI sandbox)
--------------------------------------
  POST /Patient  — create    < 4000ms (CI runners need extra headroom)
  GET  /Patient  — read      < 2000ms
  DELETE         — delete    < 2000ms
  95th percentile response   < 5000ms
"""

from __future__ import annotations

import random
import time
from dataclasses import dataclass
from typing import List, Optional


# ------------------------------------------------------------------ #
#  SLA Thresholds                                                      #
# ------------------------------------------------------------------ #

@dataclass
class FhirSLA:
    """
    Service Level Agreement thresholds for FHIR Patient API.

    These are the performance contracts the API must honour.
    Exceeding these thresholds triggers a performance regression alert.
    """
    create_ms:      int = 4000  # POST /Patient — 4s allows for CI runner variance
    read_ms:        int = 2000  # GET  /Patient/{id}
    delete_ms:      int = 2000  # DELETE /Patient/{id}
    p95_ms:         int = 5000  # 95th percentile across all requests
    error_rate_pct: float = 1.0  # max 1% error rate


# ------------------------------------------------------------------ #
#  Performance result                                                  #
# ------------------------------------------------------------------ #

@dataclass
class PerformanceResult:
    """
    Result of a single performance measurement.

    status_code is None when no HTTP response arrived at all (connection
    refused, proxy block, DNS failure, timeout), and `error` holds the real
    cause. Before December 3, 2026 this case was recorded as status code 0
    with the error discarded, so a blocked network surfaced as a misleading
    "assert 0 == 201" that looked like an API bug.
    """
    operation:   str
    duration_ms: float
    status_code: Optional[int]
    passed_sla:  bool
    sla_limit_ms: int
    error:       Optional[str] = None
    resource_id: Optional[str] = None   # id of a created resource, so callers need not create a second one

    @property
    def got_response(self) -> bool:
        return self.status_code is not None

    def summary(self) -> str:
        status = "PASS" if self.passed_sla else "FAIL"
        outcome = f"HTTP {self.status_code}" if self.got_response else f"NO RESPONSE ({self.error})"
        return (
            f"{status} | {self.operation} | "
            f"{self.duration_ms:.0f}ms / {self.sla_limit_ms}ms SLA | "
            f"{outcome}"
        )

    def github_warning(self) -> str:
        """
        A GitHub Actions ::warning:: line with the measured ms and the limit.

        The performance job is non-blocking, so this annotation is what makes
        a slow run visible in the run summary.
        """
        message = f"{self.operation} took {self.duration_ms:.0f} ms, limit {self.sla_limit_ms} ms"
        if not self.got_response:
            message += f" (no response: {self.error})"
        # Workflow commands are one line; GitHub decodes these escapes.
        message = message.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
        return f"::warning title=FHIR latency::{message}"


def _resource_id(response) -> Optional[str]:
    """The created resource's id from a 2xx JSON body, or None. Never raises."""
    if not 200 <= response.status_code < 300:
        return None
    try:
        body = response.json()
    except ValueError:
        return None
    return body.get("id") if isinstance(body, dict) else None


# ------------------------------------------------------------------ #
#  Lightweight performance checker (no Locust required)               #
# ------------------------------------------------------------------ #

class FhirPerformanceChecker:
    """
    Lightweight performance checker using httpx directly.

    Used by pytest tests so performance assertions run in CI
    without requiring a full Locust installation.

    Example
    -------
        checker = FhirPerformanceChecker(base_url="https://hapi.fhir.org/baseR4")
        result = checker.measure_create_patient()
        assert result.passed_sla, result.summary()
    """

    def __init__(
        self,
        base_url: str = "https://hapi.fhir.org/baseR4",
        sla: Optional[FhirSLA] = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.sla      = sla or FhirSLA()
        self._results: List[PerformanceResult] = []

    def _build_patient_payload(self) -> dict:
        """Build a minimal valid FHIR R4 Patient payload."""
        return {
            "resourceType": "Patient",
            "name": [{"use": "official", "family": f"PerfTest{random.randint(1000, 9999)}"}],
            "gender": "unknown",
        }

    def measure_create_patient(self) -> PerformanceResult:
        """Measure POST /Patient response time against SLA."""
        import httpx

        payload = self._build_patient_payload()
        start   = time.perf_counter()

        try:
            response = httpx.post(
                f"{self.base_url}/Patient",
                json=payload,
                headers={"Content-Type": "application/fhir+json"},
                timeout=5.0,
                follow_redirects=True,
            )
            duration_ms = (time.perf_counter() - start) * 1000
            result = PerformanceResult(
                operation="POST /Patient",
                duration_ms=duration_ms,
                status_code=response.status_code,
                passed_sla=duration_ms <= self.sla.create_ms,
                sla_limit_ms=self.sla.create_ms,
                resource_id=_resource_id(response),
            )
        except httpx.TransportError as e:  # network only; bugs in this harness still raise
            duration_ms = (time.perf_counter() - start) * 1000
            result = PerformanceResult(
                operation="POST /Patient",
                duration_ms=duration_ms,
                status_code=None,
                passed_sla=False,
                sla_limit_ms=self.sla.create_ms,
                error=f"{type(e).__name__}: {e}",
            )

        self._results.append(result)
        return result

    def measure_read_patient(self, patient_id: str) -> PerformanceResult:
        """Measure GET /Patient/{id} response time against SLA."""
        import httpx

        start = time.perf_counter()
        try:
            response = httpx.get(
                f"{self.base_url}/Patient/{patient_id}",
                headers={"Accept": "application/fhir+json"},
                timeout=5.0,
                follow_redirects=True,
            )
            duration_ms = (time.perf_counter() - start) * 1000
            result = PerformanceResult(
                operation="GET /Patient/{id}",
                duration_ms=duration_ms,
                status_code=response.status_code,
                passed_sla=duration_ms <= self.sla.read_ms,
                sla_limit_ms=self.sla.read_ms,
            )
        except httpx.TransportError as e:  # network only; bugs in this harness still raise
            duration_ms = (time.perf_counter() - start) * 1000
            result = PerformanceResult(
                operation="GET /Patient/{id}",
                duration_ms=duration_ms,
                status_code=None,
                passed_sla=False,
                sla_limit_ms=self.sla.read_ms,
                error=f"{type(e).__name__}: {e}",
            )

        self._results.append(result)
        return result

    def summary(self) -> str:
        """Return performance summary across all measurements."""
        if not self._results:
            return "No measurements recorded."

        passed = sum(1 for r in self._results if r.passed_sla)
        total  = len(self._results)
        no_response = sum(1 for r in self._results if not r.got_response)
        durations = [r.duration_ms for r in self._results]
        avg_ms = sum(durations) / len(durations)

        lines = [
            "Performance Summary",
            f"  Total measurements : {total}",
            f"  Passed SLA         : {passed}/{total}",
            f"  No response        : {no_response}/{total}",
            f"  Average duration   : {avg_ms:.0f}ms",
            f"  Max duration       : {max(durations):.0f}ms",
            f"  Min duration       : {min(durations):.0f}ms",
        ]
        return "\n".join(lines)
