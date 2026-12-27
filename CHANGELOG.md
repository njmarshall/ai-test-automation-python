## 2026-12-26
- test(integration): the staging-only prior authorization test is now visible in CI as skipped (tracker row 55)
  - before: no CI job named tests/integration/test_customer_journey_contract.py and the test had no marker, so
    test_patient_can_use_approved_authorization was in no report. The staging rule was only in its docstring
  - new staging_only marker and skip_staging_only() in shared/config/environment.py, the opposite of sandbox_only: runs
    only when TEST_ENV=staging. The skip happens before any fixture starts, so no browser and no network call in CI
  - the file is added to the Patient Scheduling Oracle job: 6 passed, 1 skipped, with the reason "staging_only: needs
    an authorized staging environment, see docstring, TEST_ENV=test"
  - 4 new unit test cases in tests/unit/test_environment.py. One fails if the test loses its marker or leaves ci.yml
  - pytest -m unit: 690 passed, 1 skipped; coverage gate passes (overall 90.1%)

## 2026-12-25
- docs(readme): real test counts from CI instead of stale ones (tracker row 45)
  - source: the JUnit reports of CI run 51882888611 on main (2103664, 2026-12-26 UTC). 928 results in 22 pytest jobs:
    923 passed, 0 failed, 4 skipped, 1 xfailed. 44 tests run in two jobs, so 884 different tests: 879 passed
  - new per-job table with a total and a "Blocks the build?" column. Non-blocking: Fintech UI, Performance Baseline, k6
  - badges: tests 399 -> 879 passing, CI jobs 17 -> 24 parallel
  - replaced "362 passed, 1 skipped", "49 unit tests" (now 577), "37 AI-generated tests" (now 36; FHIR 10 -> 9) and
    "17 parallel CI jobs" (now 24, plus the results summary job)
  - lists the 4 skipped tests, the 1 xfail by design and the 4 quarantined tests from tests/flaky_registry.json. The 3
    that may be retried passed on the first try: their job logs have no RERUN line and no "rerun" in the pytest summary

## 2026-12-22
- ci(performance): a slow or unavailable public HAPI FHIR server no longer fails PR checks (tracker row 46)
  - performance-tests and k6-baseline are non-blocking (job-level continue-on-error: true), because hapi.fhir.org is
    a server we do not control. The JUnit upload is unchanged
  - removed --reruns 2 --reruns-delay 5 from the performance command: reruns hide slowness
  - a missed latency limit writes a GitHub ::warning:: with the measured ms and the limit, in both jobs. New
    PerformanceResult.github_warning() and shared/performance/k6/utils/github_warnings.js
  - test_performance_sla_configuration makes no HTTP calls, so it moved from tests/performance to
    tests/unit/test_fhir_performance_checker.py and stays in the blocking gate

## 2026-12-21
- test(petstore): known upstream issue test for swagger-api/swagger-petstore#263, the same as the Java
  updateUser_differentId_knownIssue263
  - new shared/testing/known_issue.py: xfail_if_upstream(bug_seen, issue_url, expected, actual, scope) calls
    pytest.xfail with "upstream <issue_url>: expected <expected>, actual <actual>. Scope: <scope>". A non-https link
    or a blank field raises ValueError, also when the bug is not seen. 42 unit tests in tests/unit/test_known_issue.py.
    New coverage floor testing: 100 (measured 100%)
  - new test_update_user_different_id_known_issue_263: create a user, PUT the same username with firstName
    "UpdatedFirst" and id + 1, then GET. Xfails only on the bug signature (PUT 200 and GET still shows the old
    firstName); otherwise it asserts PUT 400 or GET firstName "UpdatedFirst". test_update_user_happy_path not changed
  - Public PetStore (2026-12-21): the test xfailed with the reason above. Fail proof: with the xfail call bypassed,
    the test failed with "Expected PUT 400 or GET firstName 'UpdatedFirst', but PUT returned 200, GET returned 200
    with firstName 'Michael'", then was restored
  - PetStore suite: 30 tests (29 passed, 1 xfailed). pytest -m unit: 684 tests (683 passed, 1 skipped); 887 tests
    collected overall; coverage gate passes (overall 90.1%)
  - README: new Known issues section. This puts PetStore back in the README for this one section; the rest of the
    2026-12-15 decision to keep PetStore out of public documents is unchanged
  - docs/petstore-parity.md: 30 Java, 30 Python; the new test is listed with the Java test, and the xfail, scope and
    cleanup differences are documented

## 2026-12-19
- test(petstore): strong PetStore assertions, the same as Java PR #44 (Java tracker row 40) (#3)
  - The doubtful assertions copied from Java in the parity change are now fixed in both repos. docs/petstore-parity.md
    lists each one, before and now
  - get pet by id and get order: the id is the one created, plus pet name "Buddy" and status "available", order status
    "placed". This restores the two id checks dropped for parity on 2026-12-17
  - delete pet not found: create a pet, delete it (200), delete it again and expect exactly 404. It no longer uses the
    fixed non_existent_id(), which anyone on the public PetStore can create
  - update pet and update user: GET the record after the PUT and check the saved fields (pet: id, name, status,
    photoUrls; user: id, username, firstName, lastName, email)
  - update user sends the created user's id. With a different id PetStore returns 200, creates a second user and the
    GET still shows the old values (swagger-api/swagger-petstore#263). new conftest fixture create_user_record
    returns the payload; create_user is built on it
  - create user: message equals the payload id as a string. Invalid status: 200 and an empty list. The titles of the
    invalid id and invalid status tests now say what they assert (404 and 200)
  - field_equals not changed. Java needed numbers compared by value (445456L vs the Integer JsonPath returns); Python's
    json gives int for every id and == compares by value. Java's 6 fieldEquals unit cases give the same result here
  - Fail proof: 14 breaks across the 7 strengthened tests (each expected value changed once, plus the update user PUT
    with a different id) all failed with the expected message, then were restored
  - PetStore suite: 29 passed in 3 runs in a row, and in 2 shuffled runs (SHUFFLE_SEED=303 and 404)
  - pytest -m unit: 640 tests (639 passed, 1 skipped); 842 tests collected overall; coverage gate passes (shared/ is
    not changed, overall 90.0%); pyflakes clean

## 2026-12-17
- test(petstore): parity with the Java PetTests, StoreTests and UserTests (11 tests to 29)
  - Step 2 of the 2026-12-15 plan (retiring the PetStore code and CI jobs) is cancelled. PetStore stays as a
    cross-framework benchmark: the same 29 tests in Java and Python, so a failure in one framework only points to the
    framework, and a failure in both points to the API. README is not changed: PetStore stays out of the public
    documents, as decided on 2026-12-15
  - Pet 12 (findByStatus runs 3 statuses), Store 6, User 11: the Java names in snake_case, the same status codes,
    fields and follow-up checks. 8 existing test functions renamed and aligned, 18 tests new (all of test_user.py)
  - Where Java documents the public PetStore instead of the spec (invalid status returns 200, invalid pet id returns
    404, login without credentials returns 200), Python does the same and keeps the Java comment
  - Each test creates and deletes its own data through per-test cleanup fixtures in conftest.py, so tests do not depend
    on run order. Python also cleans up the 4 tests that leave data behind in Java
  - Two checks from main were dropped for parity: get pet and get order asserted the returned id; Java only checks
    that id exists. Listed with the other doubtful Java assertions in docs/petstore-parity.md
  - new: ResponseValidator.is_2xx() and content_type(); TestDataFactory.random_id, non_existent_id, pet_payload,
    user_payload. 18 new unit tests (12 for the validator, 6 in the new tests/unit/test_test_data_factory.py)
  - Fail proof: 3 negative tests (one each for pet, store and user) set to expect 200 instead of 404 failed with
    "Expected status 200, got 404", then were restored
  - PetStore suite: 29 passed in 3 runs in a row, and in 2 shuffled runs (SHUFFLE_SEED=101 and 202)
  - The factory tests keep the coverage gate green: without them dataprovider fell to 87.3%, under its 90% floor,
    because only the live PetStore tests called the new builders. Now 98.7%; overall 90.0%
  - pytest -m unit: 640 tests (639 passed, 1 skipped); 842 tests collected overall; pyflakes clean
- feat(weather): Open-Meteo suite with a structure drift check (first slice, offline tested)
  - Terms checked today: free API is non commercial only, under 10,000 calls a day, 5,000 an hour, 600 a minute,
    CC BY 4.0 attribution. Recorded in projects/weather/README.md; the client stops after 50 calls per run
  - new: shared/contract/shape_diff.py. Compares the shape of two JSON documents and classifies the change as
    identical, additive or breaking (a removed field, a retyped field, or a field that can now be null is breaking).
    Plain code, not AI: the exact answer to "did the structure change" must not be guessed
  - new: projects/weather: config, client (Facade, call budget, User-Agent), the forecast contract (required fields,
    hourly steps, units, physical value ranges, equal array lengths), a stored shape snapshot
  - Live tests (4) skip unless RUN_LIVE_WEATHER=1. They have NOT yet run against the real service: the sandbox that
    wrote them has no network. The stored snapshot and sample are marked synthetic; scripts/record_open_meteo.py
    records the real response and makes the drift test start asserting
  - new: 54 unit tests across shape_diff, the contract and the client. Mutation smoke: shape_diff 11 of 11
    killed, forecast_contract 13 of 13 killed (scripts/mutation_smoke.py now covers four modules)
  - Coverage floor raised: contract 70 to 90 (actual 93.7). Overall 89.9
  - pytest -m unit: 622 tests (621 passed, 1 skipped); 806 tests collected overall

## 2026-12-16
- docs(readme): UI test line corrected to 9 tests across 3 domains (PetStore had 3 of the 12)
- fix(insurance): all_items_have_field_value raised NameError instead of reporting the mismatch
  - Found by pyflakes. A damaged line in its failure message named a variable that did not exist, so a real mismatch (an
    item with the wrong userId) failed with "NameError: name 'body' is not defined" instead of saying which item was wrong
  - The message now names the field, the expected value and the value found
  - new: tests/unit/test_insurance_validator.py (5 tests). Confirmed the old code raised NameError on the same input
- chore(lint): projects/ and tests/integration are pyflakes clean except for generated files and one unused variable
  - Removed 21 unused imports, 3 unused variables and 3 f-strings with no placeholders
  - Left on purpose: test_patient.py computes new_family in the update test but never checks it, so the test does not
    verify the updated family name its docstring promises. That is a live test, so it needs a run with network
  - pytest -m unit: 568 tests (567 passed, 1 skipped); 748 tests collected overall; coverage gate passes

## 2026-12-15
- docs: PetStore removed from the public documents (step 1 of 2)
  - README, PLAYBOOK, the playbook doc, the architecture diagram, the interview script and the test pyramid no longer
    present PetStore as a domain. The code, its 14 tests and its two CI jobs are unchanged; retiring them is step 2
  - The architecture diagram's fourth domain box now shows the sql suite
  - The interview script said "136 tests", which was far out of date. It now says more than 700 (743 collected)
  - Fixed docs/architecture.svg: a pasted terminal line ("% cat ...") on line 1 made it invalid XML, so viewers could
    refuse to draw it
  - Older history entries in CHANGELOG.md and docs/coverage-policy.md still mention PetStore on purpose
- feat(config): TEST_ENV (test, staging, production) and a sandbox_only marker
  - Until now the repo had no notion of which environment a run was aimed at. Some tests assert how the FAKE API behaves
    (POST returns id 101, DELETE returns {}), which is false against any real system
  - new: shared/config/environment.py. TEST_ENV is test (default), staging or production. A misspelled value raises an
    error instead of silently meaning test
  - new: @pytest.mark.sandbox_only. The root conftest skips these tests unless TEST_ENV is test, and the skip reason names
    the environment. Registered in pytest.ini
  - Tagged the two insurance tests that depend on JSONPlaceholder. The file changed, so its baseline fingerprint was
    refreshed and it stays pending-review until a human approves it
  - The insurance generator spec now tells the model to tag simulation dependent tests. A unit test fails if a
    regeneration drops the tags
  - new: tests/unit/test_environment.py (10 tests), including an end to end pytester run under TEST_ENV=production

## 2026-12-11
- feat(ai): baseline versioning for the AI-generated test files (Phase B)
  - The three files under projects/*/api/ai/generated/ are the framework's AI baselines. Nothing recorded which model
    wrote them or who reviewed them, and two were hand-edited after generation with no recorded review
  - new: projects/ai_generated_manifest.json: model, generator, date, sha256 fingerprint, status, reviewer per file
  - new: scripts/ai_baselines.py with status, record and approve commands
  - new: tests/unit/test_ai_baselines.py (8 tests). Fails on an untracked file, a missing file, or a file changed since
    its last review. Warns, never fails, when a file is pending review or came from a model other than the pinned one:
    a model upgrade is a re-baselining event a human signs off
  - The three generator scripts now record each new file as pending-review with GENERATOR_MODEL, and print the pinned
    model instead of a hardcoded "claude-sonnet-4-6". The model pinning guard now scans them and also catches bare model
    ids inside strings
  - All three files start as pending-review (generated June and July 2026). Model claude-sonnet-4-6, taken from git
    history: the generator's DEFAULT_MODEL at each generating commit. Approval is left to the framework owner.
    See docs/ai-baselines.md
  - pytest -m unit: 552 tests (551 passed, 1 skipped); coverage 89.3%
- test(guardrails): mutation testing of DataGuard: 17 of 17 real mutants killed
  - Planted 18 bugs in shared/guardrails/data_guard.py (missing and unexpected columns, empty cells, minimum and
    maximum, off-by-one on the minimum, whole numbers, prefix-only pattern match, enums, yes/no, dates, personal data,
    duplicate ids, row rules, the always-run approval check, Excel row numbers). 17 were killed by the existing tests
  - The survivor was an equivalent mutant: removing parse_bool's bool shortcut changes nothing, because str(True) is
    "True". No test can catch it and none is needed; it is left out of the saved list
  - scripts/mutation_smoke.py now runs both safety gates (healing_policy.py 15 mutants, data_guard.py 17 mutants)
- feat(data): CSV review copies of the analyst-owned Excel sheets (Phase C)
  - Git stores .xlsx as binary, so a pull request that changed a scenario sheet showed only "binary file changed"
  - new: scripts/export_sheet_csv.py writes a plain CSV next to every projects/**/data/*.xlsx (stable column order,
    TRUE/FALSE, ISO dates, Excel lock files ignored); --check exits 1 if a copy is missing or stale. The .xlsx stays
    the source of truth; the CSV is generated, never edited by hand
  - new: loan_scenarios.csv and prior_auth_scenarios.csv
  - new: tests/unit/test_sheet_csv_copies.py (5 tests): every committed sheet has a current copy, so a sheet change
    cannot be merged without its readable diff; one changed cell shows as exactly one changed line
  - chore(payments): removed 8 unused imports from the payments client, sandbox and models (4a036d6)
  - pytest -m unit: 541 tests (540 passed, 1 skipped)

## 2026-12-10
- feat(agent): ClaudeProposer gives TestDataAgent creative scenario ideas behind the same safety rules (Phase C)
  - new: shared/agent/claude_proposer.py. Asks Claude for new scenarios the sheet does not cover, listing only the
    input columns with their types, ranges and allowed values. The prompt is PHI scrubbed with InputGuard and each call
    is recorded by AiObserver (call name test_data_proposal) for cost telemetry
  - The rule: the AI proposes, the formula decides, the human approves. Claude's reply keeps input columns only; any
    expected value, decision, risk, owner, enabled flag or id it writes is dropped and listed in dropped_keys. The agent
    then overwrites those columns again whatever the proposer returns: the loan formula sets expected values, a
    prior-auth decision stays blank, rows start disabled, UNASSIGNED and unrated
  - Every idea still goes through DataGuard (an out-of-range term is reported, not trusted) and the duplicate check
  - A reply that is not a JSON list of objects gives no rows and a reason, never a crash; fenced JSON is accepted
  - The real call raises if ANTHROPIC_API_KEY is missing, so an empty run cannot pass silently
  - new: tests/unit/test_claude_proposer.py (15 tests, fake Claude, no network), including a rogue proposer that filters
    nothing, to prove the agent enforces the rules on its own
  - Coverage: claude_proposer.py 96.7%, agent 88.5%, overall 89.3%. Floors raised: agent 87 to 88, overall 88 to 89
  - pytest -m unit: 536 tests (535 passed, 1 skipped)

## 2026-12-09
- feat(dataprovider): analysts select scenarios from the sheet with enabled, tier and risk columns (Phase C)
  - Both sheets gain enabled (yes/no), tier (smoke, regression, full) and risk (high, medium, low). Initial values set
    by the framework owner: all enabled; LOAN-001, LOAN-006, AUTH-001, AUTH-002 in smoke; high risk on the max
    principal, zero-rate, subprime, denied MRI, urgent cardiac and experimental-procedure rows. Edit in Excel to change
  - new: shared/dataprovider/scenario_selection.py as_params(): a disabled row is skipped with its owner named; tier
    smoke and regression become pytest marks; risk high becomes @high_risk. Both Excel test files use it. On the real
    sheets: pytest -m smoke runs 11 tests, pytest -m high_risk runs 17
  - DataGuard: new bool cell kind (Excel True/False or yes/no) and the three columns in both schemas
  - TestDataAgent proposes rows with enabled=no, tier=full and risk blank: risk is the analyst's judgment, left blank
    like any expected result
  - Found while testing: a pasted proposal with blank risk was reported only as "risk is empty", because a cell error
    skipped the row rules. The human_approved rule now always runs, so "not yet approved" is never hidden
  - pytest.ini: regression and high_risk markers. Root conftest enables pytester for an end-to-end marker test
  - new: tests/unit/test_scenario_selection.py (6 tests) plus DataGuard selection tests
  - pytest -m unit: 520 tests (519 passed, 1 skipped). Coverage 89.1%
- feat(agent): TestDataAgent proposes scenario rows; a human approves (12-month plan Phase C)
  - new: shared/agent/test_data_agent.py. Proposes rows the approved sheet does not cover, gives them new ids, marks them
    origin "Proposed by TestDataAgent" and owner UNASSIGNED, runs DataGuard on every proposal, and writes a NEW workbook
    with a "proposed" tab and a "dataguard_notes" tab. The approved sheet is never written
  - The oracle rule: expected results are filled only when a formula can compute them. Loans: 7 boundary cases (smallest
    and largest principal, 1 and 480 months, 0.01% and 100% rates, zero-rate rounding) with payment and interest from
    loan_math. Prior auth: 16 uncovered plan and procedure combinations, decision and denial reason left blank, and
    DataGuard reports each as needing an analyst
  - new DataGuard rule human_approved (both schemas): an approved sheet may not hold rows still marked as proposed or
    owned by UNASSIGNED, so pasting proposals without review fails at load
  - Deterministic proposers, so the agent is fully testable offline; a model-backed proposer can sit behind the same
    interface and would pass through the same oracle rule and DataGuard check
  - new: tests/unit/test_test_data_agent.py (10 tests). test_data_agent.py 100%; agent package 87.8%; floor 85 to 87
  - pytest -m unit: 504 tests (503 passed, 1 skipped)
- feat(guardrails): DataGuard validates analyst-owned Excel sheets before any test runs (12-month plan Phase C, started early)
  - new: shared/guardrails/data_guard.py. Checks required and unexpected columns (with a "did you mean" hint for header
    typos), cell type, range, allowed values and format, cross-field row rules, duplicate ids, and personal data shapes
    via InputGuard (the error names the kind of data, never the value). Reports Excel row numbers and the fix; raises
    one DataGuardError listing every problem, so a bad sheet fails at collection
  - new: shared/guardrails/sheet_schemas.py. LOAN_SCHEMA (amount, term and rate ranges; expected payment and total
    interest must equal the Decimal amortisation formula) and PRIOR_AUTH_SCHEMA (CPT and ICD-10 formats, decision enum,
    DENIED needs a reason, APPROVED must not have one); both check provenance dates
  - Both Excel-driven test files now load through DataGuard. The committed sheets pass
  - Replaying the November 11 loan sheet: DataGuard flags each wrong value by row with the value to use. Correction to
    the November record and the Article 18 draft: with exact cent matching, 6 of 7 payments were wrong, not 5;
    LOAN-003 was 2 cents off and the old two-cent tolerance hid it
  - Found while testing: with a column missing, row rules crashed with KeyError on every row; they now run only when
    the sheet's structure is valid
  - refactor: amortisation moved from test_loan_scenarios_excel.py to projects/fintech/api/models/loan_math.py, one home
    for the formula used by the tests, the property tests and DataGuard
  - new: tests/unit/test_data_guard.py (32 tests). data_guard.py 96.7%, sheet_schemas.py 100%
  - Coverage: overall 88.2%. Floor raised 87 to 88. pytest -m unit: 493 tests (492 passed, 1 skipped)

## 2026-12-08
- test(agent): mutation testing of the healing policy found 3 test gaps; all now closed
  - Planted 15 small bugs in shared/agent/healing_policy.py, one at a time. The 29 tests (94% line coverage) killed
    12. Survivors: keyword arguments were never compared (value=True to value=False slipped through), status_in was
    not watched (status_in(200, 201) loosened to include 422 went unnoticed), and nothing checked that only
    pytest.raises (not any object's .raises()) counts as an expectation
  - 3 tests added to tests/unit/test_healing_policy.py; mutation score now 15 of 15
  - new: scripts/mutation_smoke.py reruns all 15 mutants in a temporary copy of the committed code (exit 1 if any
    survive). Full mutmut across shared/ remains planned for Phase D
- chore(lint): shared/ and tests/unit/ are now pyflakes-clean (13 warnings fixed: unused imports, two f-strings with
  no placeholders, two redundant `pass` after docstrings). Also removed the 3 warnings in shared/performance (db26411).
  No behavior change: pytest -m unit 455 tests (454 passed, 1 skipped), coverage gate passed. About 40 warnings remain
  in projects/ and tests/integration/, mostly unused imports in AI-generated tests and UI page objects

## 2026-12-05
- feat(observability): LLM cost telemetry per run, per test and per model (12-month plan Phase B)
  - Found: the DeepEval judge (ClaudeJudge), the largest LLM spender in CI, was not measured at all; AiObserver priced
    every call with one hard-coded rate whatever the model; costs lived in memory only and named no test
  - new: shared/observability/llm_cost.py. Exact Decimal prices per million tokens per exact model id; a run-wide
    ledger tagging each call with its test and model; a JSON report with totals, a per-test breakdown (most expensive
    first) and every call. A model with no price is reported as unpriced, never priced at a guessed rate
  - AiObserver.record_tokens takes the model (defaults to the pinned generator) and feeds the ledger;
    ClaudeJudge.generate now records its token usage too
  - new: root conftest.py tags calls with the running test and writes the report when LLM_COST_REPORT is set.
    Opt-in on purpose: unit tests feed made-up token counts, and a report of fake spending would hide real drift
    (the first draft wrote a "$0.10 across 29 calls" report on every unit run)
  - ci.yml deepeval job: sets LLM_COST_REPORT, writes a cost table to the GitHub run page, uploads the JSON
  - test_model_pinning: the price table is the one other file allowed to name models; new guard that every pinned
    model has a price, so changing the model without its price fails the build
  - new: tests/unit/test_llm_cost.py (8 tests, including the judge now being measured)
  - Coverage: evaluation 50.9% to 59.0%, overall 87.1%. Floors raised: evaluation 50 to 55, overall 86 to 87
  - pytest -m unit (plain pytest): 455 tests (454 passed, 1 skipped)

## 2026-12-04
- test(fintech): property-based tests for the loan payment math (tests/unit/test_loan_math_properties.py)
  - 4 rules, 300 random loans each (principal $100 to $1,000,000, rate 0.01% to 36%, term 1 to 480 months):
    payments cover the principal within rounding; a higher rate never lowers the payment; a longer term never
    raises it; a zero-rate loan charges no interest. All pass: no defect found
  - pytest -m unit gains 4 tests

## 2026-12-03
- fix(performance): test_read_patient_within_sla creates one patient on the public sandbox, not two
  - It measured a create, then made a second raw httpx.post just to get an id to read. Every run left an extra record
    on the shared public HAPI server and doubled its exposure to network failures
  - measure_create_patient now returns resource_id (from a 2xx JSON body, never raises); the read test uses it
  - 2 new unit tests (local FHIR stub and a refused connection)
- fix(performance): the FHIR performance harness no longer hides network failures as HTTP status 0
  - Found December 2 by the Triage Agent: with the network blocked, test_performance_baseline failed with
    "assert 0 == 201", which reads like an API bug. FhirPerformanceChecker caught every Exception, recorded
    status_code=0 and discarded the error
  - Fix: catch only httpx.TransportError (connection refused, proxy, DNS, timeout) so bugs in the harness still
    raise; record status_code=None plus the real error; new got_response property; summary() shows
    "NO RESPONSE (cause)" and counts no-response measurements; timing uses the monotonic time.perf_counter()
  - test_performance_baseline.py asserts got_response first. Offline, the failure now reads:
    "No HTTP response from POST /Patient: ProxyError: 403 host is not on the allow list"
  - The Triage Agent now classifies it by its real cause (proxy_or_network); the status-0 rule stays as a fallback
  - new: tests/unit/test_fhir_performance_checker.py (8 tests, localhost only: a real refused connection, a local
    FHIR stub, a simulated harness bug). Against the previous harness, 7 of 8 fail
  - pytest -m unit (plain pytest): 440 tests (439 passed, 1 skipped). Coverage gate passed
- fix(triage): an invalid or revoked API key is a config problem, never "known flaky"
  - Found from the December 2 CI failure: anthropic.AuthenticationError 401 "invalid x-api-key" in the deepeval job.
    That test is in the flaky registry, so the Triage Agent labelled it known_flaky and hid an invalid secret
  - New rule invalid_credentials (missing_config, run-level, so it wins over the flaky registry). Matches
    credential-specific text only; a bare "assert 401 == 200" from an API under test stays a real_bug
  - 2 new tests using the exact message from the CI log
- fix(deepeval): no retries on a rejected credential
  - test_ai_generated_tests_are_relevant retried 4 times on the invalid key, delaying the real error.
    Its flaky marker now has rerun_except=["AuthenticationError", "PermissionDeniedError"]
  - Verified in a scratch suite: an AuthenticationError fails at once with no rerun; a judge-score failure still reruns
- docs(changelog): corrected the 2026-11-27 claim that the nightly flake hunt was verified with the exact CI command.
  Verification now uses plain `pytest`, as CI does: it reproduces the "No module named 'tests'" error with the old
  command and passes with the fixed one (99344a8)
- pytest -m unit (plain pytest, as CI runs it): 432 tests (431 passed, 1 skipped). Coverage gate passed

## 2026-12-02
- feat(agent): Triage Agent classifies every CI failure by root cause and routes it (12-month plan Phase B)
  - new: shared/agent/triage_agent.py. Reads JUnit XML; ordered rules classify each failure as environment,
    missing_config, tooling, timing, schema_drift, known_flaky, real_bug or unknown, with the matched evidence;
    groups failures by normalised message; routes each category to who acts. Only timing and schema_drift are
    healable. A model classifier is consulted only when no rule matches, sees a PHI-scrubbed message, and cannot
    invent a category or claim known_flaky
  - Built against real data: the live-API suite run with no internet gave 95 failures. Triage: 92 environment,
    2 missing secret, 1 tooling, 0 real bugs, 5 root causes
  - Found in that data: 2 AssertionErrors (assert 0 == 201) came from the performance harness recording a missing
    HTTP response as status 0. The November 29 healing gate alone would have called them real bugs. Rule: status 0
    means no response, never "the API said no"
  - Fixed while building: run-level causes (network, secrets, tooling) now win over the flaky registry, so a
    known-flaky label can never hide an outage; pytest setup-error wrappers group with the same error in a test body;
    node ids are pasteable into pytest
  - nightly.yml: on failure, triages every JUnit report, writes the summary to the GitHub run page, and includes it
    in the failure issue
  - new: tests/unit/test_triage_agent.py (29 tests) using the real captured messages
  - Coverage: triage_agent.py 98.6%, agent package 85.2%, overall 86.4%. Floors raised: agent 80 to 85, overall 85 to 86

## 2026-11-29
- fix(agent): self-healing may change how a test runs, never what it expects (12-month plan Phase B)
  - Found: SelfHealingAgent's prompt told Claude to "fix ONLY the failing assertion", its docstring example healed
    `status == 201` into `status in (201, 422)`, and test_heal_passes_with_valid_fix asserted PASS for exactly that fix.
    A real bug (the API returning 422) would have been healed into a green test with a JIRA ticket calling it healed
  - new: shared/agent/healing_policy.py with two gates
    - Before Claude: an assertion failure is classified as a real bug and REFUSED without an API call (no cost)
    - After Claude: every expectation in the original test (assert statements, pytest.raises, and validator checks
      such as .status(201) or .field_equals("id", x)) must survive unchanged; any removed, loosened or rewritten
      expectation REJECTS the fix. Adding expectations is allowed. Fenced code from Claude is unwrapped first
    - Accepted trade-off: a field rename inside an assertion is also rejected; the gate may refuse a good heal but
      must never accept a bad one
  - SelfHealingAgent: both gates wired in; new status REFUSED; prompt now says never change an assertion and to reply
    CANNOT_HEAL instead; misleading docstring example replaced
  - Tests: test_heal_passes_with_valid_fix renamed test_heal_rejects_fix_that_loosens_the_assertion and now asserts
    REJECTED. Three other agent and JIRA tests switched from assertion errors to timeouts, import and key errors so
    they still test what they meant to test, and the JIRA hook test's "fix" no longer throws away every assertion
  - new: tests/unit/test_healing_policy.py (29 tests): 8 must-refuse fixes (loosened status, changed status, changed
    value, removed check, deleted assert, assert True, widened exception, vacuous assert), plus duplicates, prose and
    syntax errors; 4 must-allow fixes; 3 end-to-end agent tests. Against the previous agent, the refuse-assertion and
    reject-loosened tests fail: it called Claude on a real bug and passed the loosened fix
  - Coverage: healing_policy.py 94.2%, agent package 80.6%, overall 85.1%. Floors raised: agent 78 to 80, overall 84 to 85
  - pytest -m unit: 385 tests (384 passed, 1 skipped)

## 2026-11-27
- ci(nightly): nightly flake hunt so order and timing dependencies are caught the next morning
  - new: tests/plugins/shuffle_order.py. Opt-in seeded random test order (SHUFFLE_SEED); the seed prints in the
    report header so any failing order can be replayed exactly; does nothing when SHUFFLE_SEED is unset
  - nightly.yml: two new steps on the offline set (unit, payments and scheduling sandboxes, SQL, per-event sequencer).
    Shuffled order with SHUFFLE_SEED set to the run number, so every night tries a new order; then 4 parallel workers.
    Unhandled exceptions in helper threads are errors in both
  - Verified locally: 313 passed shuffled, 313 passed on 4 workers. Correction (December 3): this was NOT verified with
    the exact CI command. Locally it ran as `python -m pytest`, which puts the repo on the import path; CI runs plain
    `pytest`, so `-p tests.plugins.shuffle_order` failed with "No module named 'tests'". Fixed in 99344a8 by running
    the shuffled step with `python -m pytest`
- fix(flaky): find and fix flaky tests by running the offline suite shuffled and in parallel
  - Method: the offline set (unit, local sandbox, Excel-driven; 417 tests) run 3 times in file order, then with a
    seeded random order, then on 4 parallel workers. File order: always green. Shuffled: errors in 2 of 3 runs.
    Old payments code in parallel: 4 failed plus 4 errors, then 2 failed (different every run)
  - Flake 1, payments sandboxes: fixed ports 8001/8002/8003, time.sleep(0.5) as readiness, and teardown that never
    waited for the server thread. A restarted module server raced the old one for the same port: "Connection refused"
  - Flake 2, patient scheduling oracle: three servers on fixed ports 8020 to 8022 that were never stopped. A second
    start failed with "address already in use" and the tests silently passed against the old server
  - new: shared/http/local_sandbox.py, run_sandbox(app). OS-chosen free port, readiness from uvicorn's started flag
    with a deadline, clear errors if the server dies or never becomes ready, teardown that joins the thread and closes
    the socket. Used by all payments fixtures and the scheduling oracle. 5 unit tests, 100% covered
  - Flake 3, async payments: 4 tests created payments that were already SUCCEEDED (the sandbox default), so the poller
    returned on its first check and never waited. Their background "process" threads fired after the test ended,
    hit a closed client, and crashed into whichever test ran next
  - Fix: those payments now start PENDING and the tests assert it; background threads are joined before the test ends.
    Proof: with the processing step deleted, the old tests still pass (they never tested waiting) and the new tests fail
  - Also: test_refunds.py and test_webhooks.py no longer import fixtures from conftest.py (pytest anti-pattern);
    PaymentClient gains a public base_url; unused imports removed
  - Verified: 5 shuffled seeds (including the 2 that failed) and 3 parallel runs, all identical, with unhandled thread
    exceptions treated as errors. Parallel run time for the offline set: about 30s shuffled serial, 17s on 4 workers
  - Coverage: shared/http 34.5% to 61.9%, overall 84.7%. Floor raised: http 35 to 60
  - pytest -m unit: 355 tests (354 passed, 1 skipped)

## 2026-11-25
- fix(guardrails): property-based tests found SSN and phone leaks in the PHI scrubber
  - new: tests/unit/test_input_guard_properties.py (Hypothesis, 400 random inputs per property). Properties: an SSN,
    phone number or email anywhere in random text is always removed; scrubbing is idempotent; scrubbed output is
    safe; text with no digits, no '@' and no trigger words is unchanged
  - Bug (first run, under 4 seconds): an SSN touching a letter leaked, e.g. '001-01-0001A', 'ssn123-45-6789',
    'id_123-45-6789'. The phone pattern had the same flaw ('tel415-555-0100'). Cause: \b needs a word/non-word
    change, and letters, digits and underscores are all word characters
  - Fix: digit lookarounds (?<!\d)...(?!\d) instead of \b for SSN and phone. Policy recorded in the test: a number
    touched by more digits is a longer number, not an SSN
  - Hypothesis's failing examples pinned with @example as permanent regression tests. Against the previous scrubber,
    the 3 SSN examples and the phone example leak; against the fix, all pass
  - requirements.txt: hypothesis==6.*
  - Plan and README: removed fintech/flex references (that code is no longer in the repo). The plan's property-based
    row now targets the PHI scrubber (started), loan amortisation and payments idempotency. Also corrected the
    plan's domain count from 6 to 5
  - pytest -m unit: 349 tests (348 passed, 1 skipped)
- feat(agent): Ticket Retesting Agent core (Phase E, started early)
  - new: shared/agent/ticket_retest_agent.py. When a ticket is marked fixed, reruns its linked tests in a fresh
    pytest process and decides: VERIFIED (all passed, comment for a human to close), STILL_FAILING (any failure,
    reopen and comment), INCONCLUSIVE (skipped or not found, comment only; silence is not evidence)
  - Cannot close a ticket by design: the TicketTracker interface it receives has no close method
  - Evidence comment lists every test with outcome and duration; failure messages pass through InputGuard so
    PHI never reaches the ticket, and are truncated to 300 characters
  - Found while testing: one renamed test id makes pytest abort the whole rerun (exit code 4), so the other tests
    never ran. The runner now falls back to one run per id and reports the missing one as not_found
  - new: tests/unit/test_ticket_retest_agent.py (15 tests). 12 use a fake runner; 3 run the real PytestRunner
    against temporary test files, offline, to prove the full rerun loop
  - Dry run only: DryRunTracker records calls. Live JIRA comment and reopen calls are not wired yet
  - Coverage: ticket_retest_agent.py 100%, agent package 65.9% to 78.2%, overall 82.6% to 84.3%.
    Floors raised: agent 65 to 78, overall 82 to 84
  - pytest -m unit: 343 tests (342 passed, 1 skipped)
- docs(plan): add Ticket Retesting Agent (Phase E) and property-based testing (Phase D) to the 12-month plan
  - Ticket Retesting Agent: when a JiraNotifier ticket is marked fixed, rerun the affected tests on the new
    build, attach evidence, and comment on the ticket. Never closes a ticket; a still-failing test reopens it
  - Property-based testing: Hypothesis on fintech/flex rules (55% split, 3-retry limit, state machine) and
    payments idempotency; any failing example becomes a permanent regression test
  - README short plan and agent inventory updated to match
  - Source: reply to a LinkedIn post listing five AI testing agents

## 2026-11-24
- fix(assertions): unit test ResponseValidator to 100% and fix the defects the tests found (first coverage ratchet)
  - Bug: field_equals("x", None) passed when "x" was missing, because body.get() returns None
  - Bug: a JSON array body made has_field check list membership and made field_equals crash with AttributeError
  - Bug: a non-JSON body or a response without elapsed_ms crashed instead of failing with a readable message
  - Fix: a JSON object guard and a missing-field sentinel; every check now fails with AssertionError and a clear message
  - new: tests/unit/test_response_validator.py (19 tests on in-memory httpx responses). Against the previous
    validator, 6 fail: 5 behavior defects and 1 improved message
  - Coverage: shared/assertions 35% to 100%, overall 80.7% to 82.6%. Floors raised: assertions 35 to 95, overall 80 to 82
  - Correction: coverage-policy.md said every API test uses ResponseValidator. Only the Petstore suite does;
    FHIR and other domains have their own validators
  - pytest -m unit: 327 tests (326 passed, 1 skipped)
- ci(coverage): per-package coverage floors for all of shared/ (12-month plan Phase A, completes Month 1)
  - Found: the shared-coverage gate measured only shared/async and shared/observability, 2 of 16 packages
  - new: coverage_thresholds.json. A floor per package, set at today's measured value rounded down, measured
    on the offline unit suite. Ratchet rule: raise freely, lower only with an ADR
  - new: scripts/check_coverage.py. Fails on any package or overall below its floor, on a new package with
    no floor, and on a stale floor. Verified to fail when a floor is set above the measured value
  - ci.yml shared-coverage job now runs pytest -m unit --cov=shared and enforces the floors
  - new: docs/coverage-policy.md. Four tiers (safety critical 90 to 95%, core logic 70 to 80%, LLM boundary
    50 to 65%, integration exercised 35%), performance scripts excluded, overall 80% (measured 80.7%)
  - Known gap recorded: shared/assertions/response_validator.py at 35% although every API test asserts through it;
    target 90% in Phase B

## 2026-11-23
- feat(flaky): quarantine registry with enforced accountability (12-month plan Phase A)
  - new: tests/flaky_registry.json. One entry per @pytest.mark.flaky test: owner, cause, reason,
    exit plan, reruns, quarantine date, introducing commit, review_by (2027-02-01)
  - Registered all 4 existing flaky tests, each with a distinct cause: live market data race,
    HAPI eventual consistency after DELETE, HAPI search index lag, LLM judge nondeterminism
  - Found: test_search_by_family_name was both skipped and marked flaky, so its retries could never run.
    Recorded as status skipped with an AsyncPoller exit plan
  - new: tests/unit/test_flaky_registry.py (11 tests). Fails the build if a flaky marker has no entry,
    an entry has no matching marker, reruns disagree, a field is missing, or review_by has passed.
    Verified against a simulated unregistered flaky test
  - pytest -m unit: 308 tests (307 passed, 1 skipped)
- docs(pyramid): test pyramid audit by evidence, and fix 70 mislabelled unit tests (12-month plan Phase A)
  - new: docs/test-pyramid.md. Tests classified by running the non-unit, non-UI suite with no outbound
    internet: unit 297 (62%), local integration 68 (14%), live external 100 (21%), UI 12 (3%)
  - Finding: 70 tests in 7 healthcare_fhir files ran offline in milliseconds but had no unit marker, so the
    suite looked 50% integration when it is 35%
  - Fix: module-level pytestmark unit on test_notification_content, test_guardrails, test_observability,
    test_exploratory_agent, test_mcp_connector, test_self_healing_agent, test_customer_journey_oracle
  - pytest -m unit: 227 to 297 tests (296 passed, 1 skipped, under 2 seconds). The nightly health check
    (-m "unit or excel") now covers the 70 at no extra cost
  - Risk recorded: 35 AI-generated tests depend on live third-party sandboxes; 13 fintech market data
    tests have no contract snapshot

## 2026-11-18
- ci(nightly): add scheduled nightly health check (12-month plan Phase A)
  - new: .github/workflows/nightly.yml. Runs every night at 10:00 UTC (02:00 Pacific) whether or not
    anyone pushed, plus manual workflow_dispatch
  - Scope: pytest -m "unit or excel". No secrets, no network, no LLM spend (226 passed, 1 skipped locally)
  - On failure: opens a single "Nightly health check failing" issue, or comments on the open one,
    so repeated failures never create duplicate issues
  - Why: ci.yml runs only on push and pull request, so dependency drift, sandbox changes, or a retired
    model would go unnoticed during weeks with no commits

## 2026-11-17
- feat(config): pin Claude model versions in one source of truth (12-month plan Phase A)
  - new: shared/config/models.py. GENERATOR_MODEL and JUDGE_MODEL, pinned to exact model ids,
    overridable with LLM_MODEL and LLM_JUDGE_MODEL
  - Bug fixed: EnvConfig defaulted to claude-sonnet-4-20250514 while five modules hardcoded
    claude-sonnet-4-6. Two sources of truth that already disagreed
  - Rewired: SelfHealingAgent, ExploratoryTestAgent, BaseTestGenerator, ClaudeJudge (both the API
    call and get_model_name), EnvConfig, and the AiObserver docstring example
  - Generator and judge kept as separate roles so a judge changeover can be measured with
    Cohen's kappa (Phase B) without changing what gets generated
  - new: tests/unit/test_model_pinning.py. Fails the build if any file under shared/ hardcodes a
    claude model string; checks EnvConfig agrees with models.py, env overrides work, and pins are
    exact ids, never aliases. On its first run it caught a missed hardcode in ClaudeJudge.get_model_name
  - pytest -m unit: 226 passed, 1 skipped. 477 tests collected

## 2026-11-15
- docs(plan): add 12-month Framework Improvement Plan (Dec 2026 to Nov 2027) and short version in README
  - new: docs/Framework_Improvement_Plan_2027.docx. Six phases extending the Q1 2027 roadmap: foundation close-out,
    observability and the diagnose step (HealingPolicy merge, Triage Agent), test data platform (three tiers,
    analyst-owned sheet columns, DataGuard, TestDataAgent), FAANG readiness and Java parity, agent set completion,
    sustain and publish
  - README: 12-Month Improvement Plan section with phase table, agent inventory (built, planned, deliberately not built),
    and next review date February 1, 2027
  - Honest Month 1 status recorded: item 1 done, items 2, 4, 5 partial, item 3 not started
- feat(markers): register excel marker and apply to both ExcelDataProvider test classes (commit 93c6844)
  - pytest -m excel selects the 39 Excel-driven tests (1 PENDING scenario skipped by design)

## 2026-11-11
- feat(dataprovider): add ExcelDataProvider — BA-owned dynamic test data from Excel fixtures (commit de9c8ff)
  - Implements Strategy pattern: ExcelDataProvider.load(path) returns list[dict], fully domain-agnostic
  - openpyxl 3.1.* added to requirements.txt for .xlsx read/write
  - Directly addresses Federal Reserve Bank of New York interview gap: Excel is the correct tool
    for regulated-industry test data (SOX, Basel III, HIPAA audits require human-readable, time-stamped
    evidence; JSON fixtures in git do not satisfy compliance auditors)
  - new: shared/dataprovider/excel_data_provider.py — load() and load_named() methods, blank-row skipping
  - new: projects/fintech/api/data/loan_scenarios.xlsx — 7 loan scenarios (personal, home improvement,
    short-term, max-principal, minimum viable, zero-interest promo, high-risk subprime)
  - new: projects/fintech/api/tests/test_loan_scenarios_excel.py — 21 parametrized tests (3 methods × 7 rows):
    monthly payment (amortisation formula ±$0.02), total interest (±$1.00), required-column guard
  - new: projects/healthcare_fhir/api/data/prior_auth_scenarios.xlsx — 8 prior-auth scenarios with real
    CPT codes (72148, 27447, 93460, 95810, 97110, 0582T) and ICD-10 diagnosis codes
  - new: projects/healthcare_fhir/api/tests/test_prior_auth_scenarios_excel.py — 23 parametrized tests
    (3 methods × 8 scenarios, 1 PENDING skipped): decision oracle, denial-reason presence, column guard
  - new: tests/unit/test_excel_data_provider.py — 13 unit tests for ExcelDataProvider itself
    (happy path, blank-row skipping, sheet targeting, load_named, all error paths)
  - pytest -m unit: 132 → 184 unit tests (+52); 184 passed, 1 skipped

## 2026-11-09
- docs(articles): Article 16 published on LinkedIn. Every Layer Passed. The Patient Still Couldn't Schedule Their Procedure.
  - Covers Phase 7: the CustomerJourneyOracle and the prior authorization sandbox, built and tested in 2026-11-01
  - 16 LinkedIn articles published total
  - Reader input after publication: a seed set of escaped defects with the layer that should have caught each one, and risk based selection of longest path journeys. Both are candidates for upcoming articles

## 2026-11-05
- fix(pytest): add tests/ to testpaths so unit suite runs locally (commit bb922de)
  - pytest.ini testpaths was `projects` only — bare `pytest` from the repo root silently skipped all 132 unit tests in tests/unit/
  - CI was unaffected (Unit Tests job explicitly targets tests/unit), but local dev runs showed 222 tests instead of 364
  - Fix: testpaths = projects tests
  - Badge updated: 362 → 364 (now reflects the full collected count)
  - Month 1 roadmap Item 1 — Foundation Hardening

## 2026-11-04
- docs(changelog): catch-up entries for Nov 1-3 and Oct 30 commits (commit 9bf9e71)
  - Added missing CHANGELOG sections for commits 0127f97, 0ded7e9, de8b6b3, 9cec8ea, 67a8fe8
  - Sections patched: 2026-11-03 (new), 2026-11-01 (extended), 2026-10-30 (extended)

## 2026-11-03
- fix(pytest): register flaky marker to eliminate PytestUnknownMarkWarning (commit 67a8fe8)
  - pytest.ini markers: added flaky with description "Tests quarantined for intermittent failures — run with retries, non-blocking in CI"
  - Root cause: @pytest.mark.flaky(reruns=3, reruns_delay=2) used in projects/fintech/api/ai/generated/test_market_data_ai.py line 193 but marker was not declared
  - Fix confirms pytest-rerunfailures plugin is active — 3 reruns fire correctly on that test class
  - 222 tests collected cleanly, 0 warnings under -W error::pytest.PytestUnknownMarkWarning
  - Month 1 roadmap Item 1 — Foundation Hardening

## 2026-11-02
- docs(readme): Article 16 LinkedIn URL added
  - URL: https://www.linkedin.com/pulse/every-layer-passed-patient-still-couldnt-schedule-neil-marshall-siz0c/
  - Published: November 1, 2026
  - Title: Every Layer Passed. The Patient Still Couldn't Schedule Their Procedure.
  - README Published Articles table row 16 now links to the live article
  - 16 articles in this series

## 2026-11-01
- feat(phase-7): CustomerJourneyOracle and prior authorization oracle tests (Article 16 code)
  - New: shared/oracle/customer_journey_oracle.py. Records step observations and judges the customer outcome separately from step success
  - New: projects/healthcare_fhir/api/prior_auth/. In-process FastAPI sandbox with a toggleable patient-notification defect, Facade client, and 3 tests (approval defect, approval fix, denial defect)
  - Sandbox runs through TestClient, no real port. Records are held in memory
  - Scope: the oracle checks the notification content the workflow produced. It does not show delivery to, or action by, a person
  - The patient scheduling oracle (2026-10-28) remains as a separate companion example
  - New CI job: prior-auth-oracle-tests, wired into test-summary needs list
  - Badge updated: 421 to 424 passing tests
- docs: corrected the 2026-10-21 entry. Article 16 had not yet been published on LinkedIn at that date
- chore: remove split-rent mock domain and held article draft from the public tree (commit 0ded7e9)
  - Removed: projects/fintech/flex/ — Flex chartered bank mock domain (62 tests)
  - Removed: articles/article16_draft.md — article draft no longer needed alongside published version
  - Removed: flex-tests CI job and its test-summary needs entry
  - README, architecture diagram labels, and earlier CHANGELOG sections updated to match
  - Test count: 424 → 362. Recoverable with git revert of this commit
- chore: ignore coverage and report artifacts (commit de8b6b3)
  - .gitignore: added coverage report directories and JUnit XML output paths
  - Prevents htmlcov/, .coverage, reports/*.xml from appearing in git status after local runs
- docs(readme): add Q1 2027 improvement roadmap link (commit 9cec8ea)
  - Callout block added below intro paragraph pointing to the quarterly roadmap doc
  - New section: Improvement Roadmap table (before Published Articles)
  - Roadmap URL: https://claude.ai/artifact/LRLECcaQ3PRjokMbWyXjqc
  - Goal: show version-to-version framework maturity progress to readers

## 2026-10-30
- ci(shared): CI hardening — pytest-timeout + shared/ coverage gate (Option C)
  - requirements.txt: added pytest-timeout==2.3.* and pytest-cov==5.*
  - unit-tests CI job: added --timeout=10 to prevent indefinitely-hanging tests from blocking CI
  - New CI job: shared-coverage — runs the 3 shared/ unit test files with --cov=shared/async --cov=shared/observability --cov-fail-under=80 (baseline: 96% actual, gate at 80% for regression safety)
  - Coverage report uploaded as artifact: reports/shared-coverage.xml
  - shared-coverage added to test-summary needs list (23 jobs total)
- test(shared): AsyncApiClient unit tests — zero-coverage gap closed (commit 0127f97)
  - New: shared/src/test/java/com/aitesting/shared/http/AsyncApiClientTest.java (Python-side mirror)
  - New: tests/unit/test_async_api_client.py — 15 tests covering the same three polling invariants as the Java suite
  - Invariants: returns on expected status, throws on terminal failure, throws on timeout
  - Technique: unittest.mock.patch("time.sleep") — no real waits, full coverage in <50ms
  - Mirrors Java AsyncApiClientTest.java — same invariants, same mock-clock approach, cross-language parity documented
  - Badge updated: 421 → 436 passing tests

## 2026-10-29
- test(shared): unit tests for three zero-coverage shared/ modules (A+B)
  - New: tests/unit/test_async_poller.py — 18 tests covering TimeoutStrategy, FixedRetryStrategy, ExponentialBackoffStrategy, AsyncPoller.poll(), AsyncPoller.poll_for_status()
  - New: tests/unit/test_event_sequencer.py — 22 tests covering SequenceResult, EventSequencer constructor, whole-sequence validation, per-event budget path, assert_valid()
  - New: tests/unit/test_ai_observer.py — 23 tests covering ObservationRecord, ObservationContext, AiObserver.observe(), is_drifting(), summary()
  - All 83 tests pass in <0.2s (no sleep, no network — time.sleep patched throughout)
  - Key technique: importlib.import_module("shared.async.x") to work around async keyword; patch("time.sleep") globally; itertools.count(step=3.0) for monotonic mock clocks in per-event budget tests
  - Badge updated: 338 → 421 passing tests

## 2026-10-28
- docs(phase-6): Phase 6 design patterns playbook added
  - New: docs/playbooks/phase6_patterns.md — Facade, Builder, Value Object, Template Method
  - Plain-English explanations with concrete code examples from Phase 6 source
  - Interview-ready one-liners and a connection diagram showing how all four wire together
- feat(phase-7): Patient scheduling oracle test added (Article 16 companion code)
  - New: tests/integration/test_patient_scheduling_oracle.py — 6 tests, all CI-runnable
  - Three FastAPI sandboxes (scheduling, availability, notification) — no external staging env
  - Ports 8020-8022 (no collision with existing sandboxes)
  - Oracle: all four services (scheduling, availability, notification, surface) must agree
  - Failure messages are patient-impact assertions ("Patient cannot confirm appointment")
  - Article 16: "Every Layer Passed. The Patient Still Couldn't Schedule."
  - New CI job: scheduling-oracle-tests; wired into test-summary needs list
  - Total tests: 338 (up from 332)

## 2026-09-25

- Article 15 published — The Database Was Correct. The Customer Still Failed.
- Fintech customer journey oracle testing
- Paul Kanaris customer journey oracle insight credited
- 15 LinkedIn articles published total

## 2026-09-26

- Payments domain expanded — refund suite added
- 14 refund tests: full refund, partial refund, over-refund guard, idempotency, 404 on unknown payment
- Total: 206 passed, 1 skipped — new high score

## 2026-09-27

- Payments domain expanded — webhook event suite added
- 15 webhook tests: payment.created, payment.succeeded, partial/full refund events, event retrieval, filtering
- FastAPI sandbox extended with /events endpoint and event log
- Total: 221 passed, 1 skipped — new high score

## 2026-09-27

- CI webhook tests failing — [Errno 98] address already in use on port 8003
- Root cause: conftest.py payment_server fixture scoped to module, not session
- Three test modules (async, refunds, webhooks) each tried to bind port 8003 in one pytest run

## 2026-09-28

- conftest.py fix: payment_server fixture scope changed from module to session
- One server instance now serves all payment test modules in a single pytest run
- Port conflict eliminated — all 44 payment tests now collect and run cleanly

## 2026-09-30

- ANTHROPIC_API_KEY GitHub Actions secret expired — DeepEval CI job failing with 401
- Regenerated API key at console.anthropic.com
- Updated ANTHROPIC_API_KEY secret at github.com/njmarshall/ai-test-automation-python/settings/secrets/actions
- DeepEval CI job green again

## 2026-10-09

- README Published Articles table fixed — Article 10 row restored (Contract Testing and FHIR)
- Article 10 URL placeholder added; Neil to update with LinkedIn URL
- Article 13 identified as the article on hold pending oracle/adaptive testing expert review
- Memory updated to reflect correct article status across series

## 2026-10-20 (README)
- Published Articles table restored to full 15 articles (rows 7-15 were missing)
- Added LinkedIn URLs for articles 7, 8, 9, 10, 11, 12, 13, 14, 15
- Article 7: Async API Testing: 5 Failure Modes Most Test Suites Miss
- Article 8: AI Quality Drift: How I Used AiObserver to Catch It Before It Became a Failure
- Article 9: I Built a Self-Healing Test Agent. The Hard Part Was Teaching It When Not to Heal.
- Article 10: Your API Tests Pass. Your Consumers Still Break. Here Is Why.
- Articles 11-15: titles and URLs confirmed from LinkedIn Articles spreadsheet
- Article 16 removed — not yet published
- Footer updated to "15 articles in this series"

## 2026-10-21
- Article 16 title agreed: Every Layer Passed. The Patient Still Couldn't Schedule Their Procedure.
- Final title agreed upon by both ChatGPT and Claude review
- Topic: healthcare patient journey oracle testing — all API layers pass but the patient-facing outcome fails
- Extends the customer journey oracle pattern from Article 15 into the healthcare domain

## 2026-10-22
- SQL data quality tests wired into CI — new parallel job: SQL Data Quality Tests (15 tests)
- Total CI jobs: 17 parallel
- Total tests: 212 passed, 1 skipped
- README badges updated: tests-212, CI jobs-17
- README Test Coverage section updated with SQL suite entry

## 2026-10-25

- fix: silence pytest-asyncio deprecation warning across all CI jobs
  - Added asyncio_mode = auto and asyncio_default_fixture_loop_scope = function to pytest.ini
  - Removed duplicate insurance and fintech marker entries from pytest.ini
- feat(phase-6): JIRA auto-ticket integration for self-healing deviations
  - New: shared/jira/jira_notifier.py — JiraNotifier Facade, JiraConfig, JiraTicketPayload, JiraTicketResult
  - SelfHealingAgent.heal() now calls JiraNotifier.notify() on every PASS result
  - Dry-run mode activates automatically when JIRA credentials are not set — CI safe
  - 21 new unit tests in tests/unit/test_jira_notifier.py
  - Compliance rationale: HIPAA/PCI/IEC 62304 environments require a human-closeable audit trail for every self-heal
- feat(phase-6): SelfHealReport builder for CI Allure output
  - New: shared/reporting/self_heal_report.py — Builder pattern, immutable BuiltReport
  - BuiltReport.to_markdown() includes compliance footer for Allure attachment
  - 19 new unit tests in tests/unit/test_self_heal_report.py
- Total unit tests: 49 (21 jira_notifier + 19 self_heal_report + 9 base_test_generator)
- Total tests: 332 (up from 292)

## 2026-11-13
- docs: Article 17 published, "The Cheapest Test That Would Have Caught It"
  - New: prior_auth/notification_content.py. Pure functions that build the notification text and state the content policy
  - New: notification content tests. Approval must carry the authorization number, denial must carry the denial reason, and unsupported statuses fail closed
  - Changed: the customer journey oracle tests now read the real message text instead of trusting a flag set by the sandbox
  - prior_auth folder: 21 tests passing
  - Correction: Article 16's oracle trusted a derived sandbox flag instead of inspecting the notification text. Fixed and explained in Article 17
  - Reader feedback credited in the article
