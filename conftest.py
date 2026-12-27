"""
Root conftest: run-wide hooks.

Environment guard: tests marked sandbox_only are skipped unless TEST_ENV=test,
and tests marked staging_only are skipped unless TEST_ENV=staging.

LLM cost telemetry (shared/observability/llm_cost.py): tags each Claude
call with the test that made it. The report is written only when
LLM_COST_REPORT names a path, which CI sets for jobs that call the real
model. Opt-in on purpose: unit tests feed the observer made-up token
counts, and a report of fake spending would hide real drift.
"""

import os

from shared.config.environment import skip_sandbox_only, skip_staging_only
from shared.observability.llm_cost import LEDGER

# pytester runs small throwaway pytest sessions inside a test
# (tests/unit/test_scenario_selection.py checks -m smoke end to end).
pytest_plugins = ["pytester"]


def pytest_collection_modifyitems(config, items):
    # @pytest.mark.sandbox_only tests run only when TEST_ENV is test (shared/config/environment.py).
    skip_sandbox_only(items)
    # @pytest.mark.staging_only tests run only when TEST_ENV is staging.
    skip_staging_only(items)


def pytest_runtest_setup(item):
    LEDGER.current_test = item.nodeid


def pytest_runtest_teardown(item):
    LEDGER.current_test = "(outside a test)"


def pytest_sessionfinish(session, exitstatus):
    target = os.environ.get("LLM_COST_REPORT")
    if not target:
        return
    path = LEDGER.write(target)
    if path is not None:
        report = LEDGER.report()
        note = f", unpriced: {', '.join(report['unpriced_models'])}" if report["unpriced_models"] else ""
        print(f"\nLLM cost: {report['total_calls']} calls, ${report['total_cost_usd']}{note} -> {path}")
