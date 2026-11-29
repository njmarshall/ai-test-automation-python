# ONCHANGE

A running log of checks and changes.

## 2026.11.29

### Fixed: Fintech UI tests blocked by a Cloudflare bot check in CI

* Failure: since about Nov 27, all three tests in `projects/fintech/ui/tests/test_coinbase_ui.py` fail in the "Fintech UI Tests (Playwright)" job (main runs 46090104424 and 46301973921). It was the only failing job. The errors were "Expected Coinbase-related title, got 'Just a moment...'" and "Expected 'Bitcoin' or 'BTC' to be visible".
* Cause: coinbase.com now serves a Cloudflare bot check to GitHub Actions runners instead of the price page. The page has the title "Just a moment...", a content-security-policy that points to `challenges.cloudflare.com`, a script from `/cdn-cgi/challenge-platform/`, and a `__cf_chl_rt_tk` token. This is an environment block, not a product or test bug.
* From a Mac (2026-11-29): no bot check. The same 3 tests pass against the live site, and `/price` redirects to `/explore`. So Cloudflare is blocking the runner, not every headless browser.
* Fix 1: `CoinbasePage.is_bot_challenge()` in `projects/fintech/ui/pages/coinbase_page.py`. It reads the page title, URL and HTML after navigation and calls `looks_like_bot_challenge(title, url, html)`. That returns True when the title is "Just a moment...", the URL contains `challenges.cloudflare.com` or `__cf_chl`, the page loads a script from `challenges.cloudflare.com`, or an inline script sets `_cf_chl_opt` / `__cf_chl`. A Turnstile widget script (`challenges.cloudflare.com/turnstile/`) does not count, because a normal page can embed one in a form.
* Fix 2: in `test_coinbase_ui.py`, each test opens the page through `_open_price_page()`. It skips with "Blocked by Cloudflare bot protection on a third-party site; not a product result" only when `is_bot_challenge()` is True. Navigation errors and every assertion still fail as before.
* Fix 3: `.github/workflows/ci.yml`: the `fintech-ui-tests` job has `continue-on-error: true`, with a comment explaining why, like the live FHIR job in the Java repo. The job name is unchanged, so check names stay the same.
* Tests: `tests/unit/test_coinbase_bot_challenge.py` (15 tests, marked `unit`, no browser, no network). It uses two saved pages in `tests/unit/fixtures/`: `cloudflare_challenge.html`, the challenge page copied from the CI run 46301973921 failure output (pytest shortened the middle of its style block), and `coinbase_price_normal.html`, a trimmed copy of the real page fetched from the Mac. It also checks each signal on its own, and that a Turnstile widget, a blank page, a 404 page and a similar title are not taken for the bot check.
* Checked locally with Playwright and no network to Coinbase: when a route served the saved challenge page, the 3 UI tests skipped with the reason above. When a route served a Coinbase-titled page with no assets, the Bitcoin and Ethereum tests failed (not skipped). Against the live site from the Mac, 3 passed. Unit suite: 284 passed (run without `test_input_guard_properties.py`, because `hypothesis` is not installed locally; CI installs it from `requirements.txt`).
* Follow-up: Decide whether to keep UI tests against a third-party production site, or point them at a page we control.

## 2026.10.24

### Added: combined test results summary in CI

* Change: every pytest job now writes `--junitxml=reports/<job-name>.xml` and uploads it as a `junit-<job-name>` artifact. A new `test-summary` job downloads them all and publishes one report with `pmeier/pytest-results-action`.
* Why: one combined results page in the workflow summary instead of reading 20 separate job logs.

## 2026.10.23

### Fixed: CI failures in performance tests and k6 install

* Commit: 52d6d44
* Failure 1: `test_performance_sla_configuration` expected `create_ms == 3000`, but `FhirSLA` sets it to 4000 on purpose for CI runner headroom. Fix: updated the test to expect 4000. The source value is unchanged.
* Failure 2: The "Install k6" step failed with NO_PUBKEY because k6 rotated its signing key and the manual gpg import was outdated. Fix: replaced the manual steps with `grafana/setup-k6-action@v1`.
* Result: CI passed.
* Lesson: When a threshold is changed in source code, update the test that checks it in the same commit.
