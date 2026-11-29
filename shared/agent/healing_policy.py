"""
healing_policy.py
-----------------
The rule that makes self-healing safe:

    A heal may change HOW a test runs.
    It may never change WHAT the test expects.

Before this module, SelfHealingAgent asked Claude to "fix ONLY the failing
assertion", and its own example healed `status == 201` into
`status in (201, 422)`. Its test suite asserted that was a PASS. A real
bug (the API returning 422) would have been healed into a green test.

Two gates enforce the rule:

1. Before Claude (classify_failure)
   An assertion failure means the system returned something the test
   did not expect. That is evidence of a real bug, not of a broken test.
   It is refused without calling Claude, so it costs nothing.

2. After Claude (check_fix)
   Every expectation in the original test must appear, unchanged, in the
   fix. An expectation is any `assert` statement, any `pytest.raises(...)`,
   and any call to a validator assertion method such as `.status(201)`
   or `.field_equals("id", x)`. Removing, loosening or rewriting one
   rejects the fix. Adding new expectations is allowed.

Trade-off, accepted on purpose: a schema-drift heal that renames a field
inside an assertion is rejected too, because the gate cannot tell a
harmless rename from a changed expectation. A human handles those. The
gate fails safe: it may refuse a good heal, it must never accept a bad one.

12-month plan: Phase B, merge the healing policy.
"""

from __future__ import annotations

import ast
import re
from collections import Counter
from dataclasses import dataclass, field
from typing import List

# Fluent assertion methods across the framework's validators
# (ResponseValidator, FhirValidator, FintechValidator, InsuranceValidator).
EXPECTATION_METHODS = frozenset({
    "status", "status_code", "status_in", "within_sla",
    "has_field", "field_equals", "resource_type", "no_operation_outcome_error",
    "has_data", "has_data_field", "data_field_equals", "data_is_list",
    "data_list_is_not_empty", "data_amount_is_positive",
    "body_equals", "is_list", "list_is_not_empty", "all_items_have_field_value",
})

_ASSERTION_FAILURE = re.compile(r"AssertionError|\bexpected\b.*\bgot\b", re.IGNORECASE | re.DOTALL)


def classify_failure(error_message: str) -> str:
    """Return 'assertion' for an assertion failure (a real bug), else 'other'."""
    return "assertion" if _ASSERTION_FAILURE.search(error_message or "") else "other"


def _call_name(node: ast.Call) -> str | None:
    if isinstance(node.func, ast.Attribute):
        return node.func.attr
    if isinstance(node.func, ast.Name):
        return node.func.id
    return None


def _call_signature(node: ast.Call) -> str:
    """The call without its receiver: `.status(201)` -> 'status(201)'."""
    args = [ast.unparse(a) for a in node.args]
    args += [f"{k.arg}={ast.unparse(k.value)}" for k in node.keywords]
    return f"{_call_name(node)}({', '.join(args)})"


def extract_expectations(source: str) -> Counter:
    """Every expectation in the source, as a multiset of normalised strings."""
    found: Counter = Counter()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Assert):
            found[f"assert {ast.unparse(node.test)}"] += 1
        elif isinstance(node, ast.Call):
            name = _call_name(node)
            if name in EXPECTATION_METHODS:
                found[_call_signature(node)] += 1
            elif name == "raises" and isinstance(node.func, ast.Attribute) \
                    and ast.unparse(node.func.value) == "pytest":
                found[f"pytest.{_call_signature(node)}"] += 1
    return found


_FENCE = re.compile(r"```(?:python|py)?\s*\n(.*?)```", re.DOTALL)


def extract_code(text: str) -> str:
    """Claude often wraps code in markdown fences; return the code inside."""
    match = _FENCE.search(text or "")
    return match.group(1) if match else (text or "")


@dataclass
class PolicyVerdict:
    allowed: bool
    violations: List[str] = field(default_factory=list)


def check_fix(original_source: str, fixed_source: str) -> PolicyVerdict:
    """Allow the fix only if every original expectation survives unchanged."""
    try:
        before = extract_expectations(original_source)
    except SyntaxError as e:
        return PolicyVerdict(False, [f"original test does not parse: {e.msg}"])
    try:
        after = extract_expectations(extract_code(fixed_source))
    except SyntaxError as e:
        return PolicyVerdict(False, [f"generated fix is not valid Python: {e.msg} (line {e.lineno})"])

    missing = before - after  # multiset difference: removed or rewritten expectations
    violations = [
        f"fix removes or changes an expectation: {expectation}"
        for expectation in sorted(missing.elements())
    ]
    return PolicyVerdict(not violations, violations)
