"""
test_environment.py
-------------------
TEST_ENV and the sandbox_only and staging_only guards (shared/config/environment.py).
"""

from __future__ import annotations

import textwrap

import pytest

from shared.config.environment import ENVIRONMENTS, get_test_env, skip_sandbox_only, skip_staging_only

pytestmark = pytest.mark.unit


class _Item:
    def __init__(self, sandbox: bool):
        self.sandbox, self.marks = sandbox, []

    def get_closest_marker(self, name):
        return object() if (name == "sandbox_only" and self.sandbox) else None

    def add_marker(self, marker):
        self.marks.append(marker)


def test_default_is_test_and_values_are_case_insensitive():
    assert get_test_env({}) == "test"
    assert get_test_env({"TEST_ENV": ""}) == "test"
    assert get_test_env({"TEST_ENV": " Staging "}) == "staging"


@pytest.mark.parametrize("bad", ["prod", "dev", "tset", "production2"])
def test_a_typo_is_an_error_not_a_silent_test(bad):
    with pytest.raises(ValueError, match="TEST_ENV"):
        get_test_env({"TEST_ENV": bad})


def test_test_env_skips_nothing():
    items = [_Item(True), _Item(False)]
    assert skip_sandbox_only(items, {}) == 0
    assert all(not i.marks for i in items)


@pytest.mark.parametrize("env", [e for e in ENVIRONMENTS if e != "test"])
def test_staging_and_production_skip_only_sandbox_tests(env):
    sandbox, normal = _Item(True), _Item(False)
    assert skip_sandbox_only([sandbox, normal], {"TEST_ENV": env}) == 1
    assert len(sandbox.marks) == 1 and not normal.marks
    assert env in sandbox.marks[0].kwargs["reason"]


def test_end_to_end_through_the_root_hook(pytester, monkeypatch):
    pytester.makeini("[pytest]\nmarkers =\n    sandbox_only: s\n")
    pytester.makeconftest(textwrap.dedent("""
        from shared.config.environment import skip_sandbox_only
        def pytest_collection_modifyitems(config, items):
            skip_sandbox_only(items)
    """))
    pytester.makepyfile(textwrap.dedent("""
        import pytest
        @pytest.mark.sandbox_only
        def test_fake_only():
            assert True
        def test_everywhere():
            assert True
    """))
    monkeypatch.delenv("TEST_ENV", raising=False)
    pytester.runpytest().assert_outcomes(passed=2)
    monkeypatch.setenv("TEST_ENV", "production")
    pytester.runpytest().assert_outcomes(passed=1, skipped=1)


class _StagingItem(_Item):
    def get_closest_marker(self, name):
        return object() if (name == "staging_only" and self.sandbox) else None


@pytest.mark.parametrize("env", [e for e in ENVIRONMENTS if e != "staging"])
def test_staging_only_is_skipped_outside_staging(env):
    staging, normal = _StagingItem(True), _StagingItem(False)
    assert skip_staging_only([staging, normal], {"TEST_ENV": env}) == 1
    assert len(staging.marks) == 1 and not normal.marks
    reason = staging.marks[0].kwargs["reason"]
    assert reason.startswith("staging_only: needs an authorized staging environment") and env in reason


def test_staging_only_runs_in_staging():
    staging = _StagingItem(True)
    assert skip_staging_only([staging], {"TEST_ENV": "staging"}) == 0
    assert not staging.marks


def test_the_customer_journey_test_is_tagged_and_in_ci():
    """It must keep its staging_only tag (no network in CI) and stay in a CI job (visible as skipped)."""
    import re
    from pathlib import Path
    path = "tests/integration/test_customer_journey_contract.py"
    assert re.search(r"@pytest\.mark\.staging_only\s+def test_patient_can_use_approved_authorization\(",
                     Path(path).read_text()), "lost its staging_only tag"
    commands = [line for line in Path(".github/workflows/ci.yml").read_text().splitlines()
                if not line.lstrip().startswith("#")]
    assert any(path in line for line in commands), "no CI job collects it"


def test_the_insurance_fake_dependent_tests_are_tagged():
    """The two tests that assert JSONPlaceholder behaviour must stay tagged, even after a regeneration."""
    import re
    from pathlib import Path
    text = Path("projects/insurance/api/ai/generated/test_policy_ai.py").read_text()
    for name in ("test_create_policy_simulated_id_is_101", "test_delete_policy_returns_empty_json_body"):
        assert re.search(rf"@pytest\.mark\.sandbox_only\s+def {name}\(", text), f"{name} lost its sandbox_only tag"
