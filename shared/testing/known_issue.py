"""
known_issue.py
--------------
Convention for tests that hit a known bug in a system we do not own.
Mirrors KnownIssue.skipIfUpstream in the Java repo.

A test xfails only when it has seen the exact bug signature; otherwise it goes
on to assert the correct behavior. Every xfail carries an issue link, the
expected and actual behavior, and where the bug applies, so the result in the
report explains itself. Never use a bare pytest.skip or @pytest.mark.skip for a
known issue: a test that does not run cannot show that the bug has been fixed.
"""

from __future__ import annotations

import pytest


def xfail_if_upstream(bug_seen: bool, issue_url: str, expected: str, actual: str, scope: str) -> None:
    """Xfail the current test when ``bug_seen`` is true.

    The arguments are checked on every call, also when the bug is not seen, so
    a known issue without a link or a full reason fails at once.

    Reason format: ``upstream <issue_url>: expected <expected>, actual <actual>. Scope: <scope>``

    Raises:
        ValueError: ``issue_url`` is not an https:// URL, or ``expected``,
            ``actual`` or ``scope`` is blank.
    """
    if (not isinstance(issue_url, str) or not issue_url.startswith("https://")
            or len(issue_url) == len("https://") or any(c.isspace() for c in issue_url)):
        raise ValueError(f"issue_url must be an https:// URL, but was {issue_url!r}")
    _require_text("expected", expected)
    _require_text("actual", actual)
    _require_text("scope", scope)

    if bug_seen:
        pytest.xfail(f"upstream {issue_url}: expected {expected}, actual {actual}. Scope: {scope}")


def _require_text(name: str, value: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must not be blank")
