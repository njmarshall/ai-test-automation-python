"""
test_known_issue.py
-------------------
Unit tests for shared.testing.known_issue.xfail_if_upstream. No network.
Same cases as KnownIssueTest in the Java repo.
"""

from __future__ import annotations

import pytest

from shared.testing.known_issue import xfail_if_upstream

pytestmark = pytest.mark.unit

URL = "https://github.com/swagger-api/swagger-petstore/issues/263"


def test_xfails_with_the_exact_reason_when_the_bug_is_seen():
    with pytest.raises(pytest.xfail.Exception) as excinfo:
        xfail_if_upstream(True, URL, "the update saved or a 400",
                          "200 but GET shows the old firstName", "swagger-petstore public site")

    assert str(excinfo.value) == (
        "upstream https://github.com/swagger-api/swagger-petstore/issues/263: "
        "expected the update saved or a 400, actual 200 but GET shows the old firstName. "
        "Scope: swagger-petstore public site")


def test_does_nothing_when_the_bug_is_not_seen():
    assert xfail_if_upstream(False, URL, "e", "a", "s") is None


@pytest.mark.parametrize("url", [
    None, "", "   ", "http://github.com/x/y/issues/1", "github.com/x/y/issues/1",
    "https://", "https://github.com/x y", "ftp://example.com/1",
])
@pytest.mark.parametrize("seen", [True, False])
def test_rejects_a_url_that_is_not_https(url, seen):
    with pytest.raises(ValueError, match="issue_url must be an https:// URL"):
        xfail_if_upstream(seen, url, "e", "a", "s")


@pytest.mark.parametrize("blank", [None, "", "   ", "\t\n"])
@pytest.mark.parametrize("seen", [True, False])
@pytest.mark.parametrize("field", ["expected", "actual", "scope"])
def test_rejects_a_blank_field(field, seen, blank):
    args = {"expected": "e", "actual": "a", "scope": "s"}
    args[field] = blank
    with pytest.raises(ValueError, match=f"{field} must not be blank"):
        xfail_if_upstream(seen, URL, **args)
