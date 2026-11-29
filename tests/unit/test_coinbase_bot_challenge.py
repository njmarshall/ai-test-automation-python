"""
test_coinbase_bot_challenge.py
------------------------------
Unit tests for CoinbasePage.is_bot_challenge() and looks_like_bot_challenge().

No browser and no network: the pages are saved HTML files in fixtures/, and
the Playwright Page is a stub that returns a saved title, URL and HTML.

  cloudflare_challenge.html   the "Just a moment..." page Cloudflare served
                              to a GitHub Actions runner (CI run 46301973921)
  coinbase_price_normal.html  a trimmed copy of the real Coinbase price page
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import pytest

from projects.fintech.ui.pages.coinbase_page import CoinbasePage, looks_like_bot_challenge

pytestmark = pytest.mark.unit

FIXTURES = Path(__file__).parent / "fixtures"
CHALLENGE_HTML = (FIXTURES / "cloudflare_challenge.html").read_text(encoding="utf-8")
NORMAL_HTML = (FIXTURES / "coinbase_price_normal.html").read_text(encoding="utf-8")

PRICE_URL = "https://www.coinbase.com/price"
NORMAL_URL = "https://www.coinbase.com/explore"
NORMAL_TITLE = "Cryptocurrency Prices, Charts, Daily Trends, Market Cap, and Highlights | Coinbase"


def _page(title: str, url: str, html: str) -> CoinbasePage:
    """A CoinbasePage over a stub Playwright Page (no browser)."""
    stub = MagicMock()
    stub.title.return_value = title
    stub.url = url
    stub.content.return_value = html
    return CoinbasePage(stub)


# ---------------------------------------------------------------------- #
#  is_bot_challenge() on the two saved pages                              #
# ---------------------------------------------------------------------- #

def test_saved_challenge_page_is_detected() -> None:
    assert _page("Just a moment...", PRICE_URL, CHALLENGE_HTML).is_bot_challenge() is True


def test_saved_normal_page_is_not_detected() -> None:
    assert _page(NORMAL_TITLE, NORMAL_URL, NORMAL_HTML).is_bot_challenge() is False


def test_is_bot_challenge_reads_title_url_and_content_from_the_page() -> None:
    page = _page(NORMAL_TITLE, NORMAL_URL, NORMAL_HTML)
    page.is_bot_challenge()
    page._page.title.assert_called_once_with()
    page._page.content.assert_called_once_with()


# ---------------------------------------------------------------------- #
#  Each signal on its own is enough                                       #
# ---------------------------------------------------------------------- #

@pytest.mark.parametrize("title", ["Just a moment...", "  just a moment...  ", "Just a moment…"])
def test_challenge_title_alone(title: str) -> None:
    assert looks_like_bot_challenge(title, PRICE_URL, NORMAL_HTML) is True


@pytest.mark.parametrize("url", [
    "https://challenges.cloudflare.com/cdn-cgi/challenge-platform/h/g/turnstile/if/ov2",
    "https://www.coinbase.com/price?__cf_chl_rt_tk=abc123",
])
def test_challenge_url_alone(url: str) -> None:
    assert looks_like_bot_challenge(NORMAL_TITLE, url, NORMAL_HTML) is True


def test_challenge_page_html_alone_without_its_title() -> None:
    """The saved challenge HTML is detected even if the title were different."""
    assert looks_like_bot_challenge("Coinbase", PRICE_URL, CHALLENGE_HTML) is True


def test_script_from_challenges_cloudflare_com() -> None:
    html = '<html><head><script src="https://challenges.cloudflare.com/cdn-cgi/challenge-platform/h/g/orchestrate/chl_page/v1"></script></head></html>'
    assert looks_like_bot_challenge(NORMAL_TITLE, NORMAL_URL, html) is True


# ---------------------------------------------------------------------- #
#  Normal pages that must still fail normally                             #
# ---------------------------------------------------------------------- #

def test_turnstile_widget_on_a_normal_page_is_not_a_challenge() -> None:
    """A normal page may embed the Turnstile widget in a form; that is not the bot check."""
    html = NORMAL_HTML.replace(
        "</head>",
        '<script src="https://challenges.cloudflare.com/turnstile/v0/api.js" async defer></script></head>',
    )
    assert looks_like_bot_challenge(NORMAL_TITLE, NORMAL_URL, html) is False


@pytest.mark.parametrize("title,url,html", [
    ("", "about:blank", ""),                                          # blank page (navigation failed)
    ("Page not found | Coinbase", "https://www.coinbase.com/price", "<html><body>404</body></html>"),
    ("Moment of truth | Coinbase", NORMAL_URL, NORMAL_HTML),          # "moment" but not the challenge title
], ids=["blank-page", "404-page", "similar-title"])
def test_other_broken_or_unexpected_pages_are_not_a_challenge(title: str, url: str, html: str) -> None:
    assert looks_like_bot_challenge(title, url, html) is False


def test_none_values_are_handled() -> None:
    assert looks_like_bot_challenge(None, None, None) is False  # type: ignore[arg-type]
