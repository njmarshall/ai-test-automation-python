"""
test_output_guard_properties.py
-------------------------------
Property-based test for OutputGuard's SSN check on generated test code.

Same policy as InputGuard (see test_input_guard_properties.py): an SSN shape
touched by more digits is a longer number and out of scope; an SSN touched by
letters, underscores or punctuation must always be flagged. Inputs are synthetic.
No patient data and no AI model call.
"""

from __future__ import annotations

import pytest
from hypothesis import HealthCheck, example, given, settings
from hypothesis import strategies as st

from shared.guardrails.output_guard import OutputGuard

pytestmark = pytest.mark.unit

GUARD = OutputGuard()
SETTINGS = settings(max_examples=400, deadline=None, suppress_health_check=[HealthCheck.too_slow])

ssns = st.builds(
    lambda a, b, c: f"{a:03d}-{b:02d}-{c:04d}",
    st.integers(1, 899), st.integers(1, 99), st.integers(1, 9999),
)
# Surrounding text that cannot break out of a Python string literal.
around = st.text(
    alphabet=st.characters(min_codepoint=32, max_codepoint=126, exclude_characters="'\"\\"),
    max_size=20,
)


@SETTINGS
@given(before=around, ssn=ssns, after=around)
@example(before="", ssn="001-01-0001", after="A")
@example(before="ssn", ssn="123-45-6789", after="")
@example(before="id_", ssn="123-45-6789", after="")
def test_ssn_inside_generated_code_is_flagged(before, ssn, after):
    if before[-1:].isdigit() or after[:1].isdigit():
        return  # a longer digit run, out of scope by policy
    code = f"def test_example():\n    value = '{before}{ssn}{after}'\n    assert value\n"
    result = GUARD.validate(code)
    assert any("SSN pattern" in f for f in result.failures), f"SSN not flagged in: {code!r}"
