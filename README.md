# AI Test Automation — Python

[![CI](https://github.com/njmarshall/ai-test-automation-python/actions/workflows/ci.yml/badge.svg)](https://github.com/njmarshall/ai-test-automation-python/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.13-blue.svg)](https://www.python.org/)
[![Tests](https://img.shields.io/badge/tests-879%20passing-brightgreen.svg)](https://github.com/njmarshall/ai-test-automation-python)
[![Domains](https://img.shields.io/badge/domains-4-orange.svg)](https://github.com/njmarshall/ai-test-automation-python)
[![CI Jobs](https://img.shields.io/badge/CI%20jobs-24%20parallel-success.svg)](https://github.com/njmarshall/ai-test-automation-python/actions)

Production-grade AI-powered test automation framework across healthcare FHIR, insurance, fintech, and payments domains. Built with enterprise design patterns, AI test generation, self-healing agents, and a complete AI quality pipeline.

> **Improvement roadmap:** [Q1 2027 Three-Month Improvement Roadmap](https://claude.ai/artifact/LRLECcaQ3PRjokMbWyXjqc) — Foundation Hardening (Nov), Observability and Intelligence (Dec), FAANG-Readiness Layer (Jan). Updated each quarter to track framework maturity version-to-version.
>
> **12-month plan:** [Framework Improvement Plan, Dec 2026 to Nov 2027](docs/Framework_Improvement_Plan_2027.docx) — six phases covering the diagnose step for self-healing, a three-tier test data platform with DataGuard and a TestDataAgent, Java parity, the remaining agents including a Ticket Retesting Agent, and property-based testing. See the [short version](#12-month-improvement-plan) below.

---

## Architecture

![Architecture](docs/architecture.svg)

---

## The 4 AI Quality Pillars

This framework implements all four pillars required for production AI test automation:

| Pillar | Implementation | Location |
|---|---|---|
| Evaluation | DeepEval + ClaudeJudge scores AI-generated tests. Score below 0.7 = rejected | `shared/evaluation/` |
| Guardrails | InputGuard scrubs PHI before Claude. OutputGuard validates generated code safety | `shared/guardrails/` |
| Observability | AiObserver tracks cost, speed, quality drift on every Claude API call | `shared/observability/` |
| Orchestration | SelfHealingAgent connects all pillars into an autonomous repair loop | `shared/agent/` |

---

## Self-Healing Agent — Direction 1 Agentic Loop

When a test fails in CI, the SelfHealingAgent orchestrates all 4 pillars automatically:

```
CI Failure Detected
      ↓
Step 1: Read failing test file
Step 2: InputGuard scrubs PHI from fix prompt     ← Guardrails
Step 3: Claude generates the fix                  ← AI Generation
Step 4: OutputGuard validates generated code      ← Guardrails
Step 5: Human approval checkpoint                 ← Safety
Step 6: AiObserver records cost/speed/quality     ← Observability
      ↓
HealingResult — PASS or REJECTED
```

---

## Domain Coverage

| Project | API Tests | UI Tests | AI-Generated | Async Tests |
|---|---|---|---|---|
| healthcare_fhir | FHIR R4 Patient, Encounter, Observation | HAPI FHIR explorer (Playwright) | 9 tests | AsyncPoller + EventSequencer |
| insurance | Policy CRUD (JSONPlaceholder) | JSONPlaceholder docs (Playwright) | 12 tests | AsyncPoller |
| fintech | Coinbase market data, exchange rates, spot prices | Coinbase price page (Playwright) | 15 tests | AsyncPoller + EventSequencer |
| weather | Open-Meteo forecast and archive: contract checks, structure drift (shared/contract/shape_diff.py). Live tests need RUN_LIVE_WEATHER=1 | n/a | n/a | n/a |
| payments | Idempotency, refunds, webhooks, async (44 tests) | — | — | AsyncPoller (6 tests) |
| sql | Data quality: NULL, uniqueness, range, schema across 3 domains (15 tests) | — | — | — |

---

## Test Coverage

Counts from the JUnit reports of [CI run 51882888611](https://github.com/njmarshall/ai-test-automation-python/actions/runs/51882888611) on `main` (commit `2103664`, 2026-12-26 UTC):

| CI job | Run | Passed | Failed | Skipped | Xfailed | Blocks the build? |
|---|---|---|---|---|---|---|
| Unit Tests | 577 | 577 | 0 | 0 | 0 | Yes |
| FHIR API Tests | 96 | 94 | 0 | 2 | 0 | Yes |
| FHIR Async Tests | 3 | 3 | 0 | 0 | 0 | Yes |
| FHIR UI Tests (Playwright) | 3 | 3 | 0 | 0 | 0 | Yes |
| Guardrails Tests | 14 | 14 | 0 | 0 | 0 | Yes |
| Observability Tests | 10 | 10 | 0 | 0 | 0 | Yes |
| Self Healing Agent Tests | 7 | 7 | 0 | 0 | 0 | Yes |
| DeepEval LLM Evaluation | 2 | 2 | 0 | 0 | 0 | Yes |
| Customer Journey Oracle Tests | 21 | 21 | 0 | 0 | 0 | Yes |
| Patient Scheduling Oracle Tests | 6 | 6 | 0 | 0 | 0 | Yes |
| Insurance API Tests | 20 | 20 | 0 | 0 | 0 | Yes |
| Insurance Async Tests | 3 | 3 | 0 | 0 | 0 | Yes |
| Insurance UI Tests (Playwright) | 3 | 3 | 0 | 0 | 0 | Yes |
| Fintech Market Data Tests | 59 | 59 | 0 | 0 | 0 | Yes |
| Async Polling Tests | 4 | 4 | 0 | 0 | 0 | Yes |
| Event Sequencer Tests | 3 | 3 | 0 | 0 | 0 | Yes |
| Fintech UI Tests (Playwright) | 3 | 1 | 0 | 2 | 0 | No (`continue-on-error`) |
| Payment Idempotency Tests | 44 | 44 | 0 | 0 | 0 | Yes |
| SQL Data Quality Tests | 15 | 15 | 0 | 0 | 0 | Yes |
| Cross-framework benchmark, API ([Known issues](#known-issues)) | 30 | 29 | 0 | 0 | 1 | Yes |
| Cross-framework benchmark, UI (Playwright) | 3 | 3 | 0 | 0 | 0 | Yes |
| Performance Baseline Tests | 2 | 2 | 0 | 0 | 0 | No (`continue-on-error`) |
| k6 Performance Baseline | n/a (k6 script, no pytest tests) | | | | | No (`continue-on-error`) |
| Shared Module Coverage Gate | n/a (reruns the unit-marked tests for coverage, not counted) | | | | | Yes |
| **Total** | **928** | **923** | **0** | **4** | **1** | |

44 tests run in two jobs (for example, the Guardrails tests also run in FHIR API Tests), so the 928 results come from **884 different tests: 879 passed, 4 skipped, 1 xfailed**.

- **4 skipped**: 2 Fintech UI tests (Cloudflare bot check on the third-party site), 1 prior authorization scenario that needs peer review, and 1 quarantined FHIR search test
- **1 xfailed by design**: a known upstream bug, see [Known issues](#known-issues)
- **4 quarantined tests** in [`tests/flaky_registry.json`](tests/flaky_registry.json), each with an owner, a cause, an exit plan and a review date: 3 may be retried and passed on the first try in this run (Fintech buy/sell price, FHIR delete patient, DeepEval relevance), 1 is skipped (FHIR search by family name)
- **36 AI-generated tests** via Anthropic SDK (FHIR, Insurance, Fintech)
- **9 Playwright UI tests** across 3 domains
- **24 parallel CI jobs** running on every push, plus a results summary job
- **Non-blocking performance jobs**: Performance Baseline Tests and k6 Performance Baseline call the public HAPI FHIR server, which we do not control. If it is slow or down, the job shows as failed and a warning in the run summary gives the measured ms and the limit, but the workflow still passes. The SLA defaults are checked in the unit tests, which do block
- **577 unit tests** — including 20 JIRA notifier, 19 SelfHealReport builder, 10 BaseTestGenerator; mocked, fast, no API calls
- **3 customer journey oracle tests** — prior authorization approval and denial, defect and fix
- **15 SQL data quality tests** — NULL, uniqueness, range, and schema checks across 3 domains

---

## Known issues

Some tests hit bugs in servers we do not own. The convention, in `shared` [`xfail_if_upstream`](shared/testing/known_issue.py) (the same rule as `KnownIssue.skipIfUpstream` in the Java repo):

* Xfail only when the test has seen the exact bug signature. Otherwise the test asserts the correct behavior, and any other result fails.
* Every xfail needs a cause label (`upstream`), an issue link, expected vs actual, and scope. The reason reads `upstream <issue link>: expected <expected>, actual <actual>. Scope: <scope>`; a non-https link or a blank field raises `ValueError`, also when the bug is not seen.
* Never a bare `pytest.skip` or `@pytest.mark.skip`: a test that does not run cannot show that the bug was fixed.

| Test | Issue | Bug signature | Xfailed in |
|---|---|---|---|
| `test_user.py::TestUser::test_update_user_different_id_known_issue_263` | [swagger-petstore#263](https://github.com/swagger-api/swagger-petstore/issues/263) | `PUT /user/{username}` with a different `id` in the body returns 200, but the `GET` still shows the old `firstName` | PetStore API Tests (public site) |

When the bug is fixed on the public site, the test passes instead of xfailing, which shows the fix. Xfailed by design: 1 test in PetStore API Tests (29 passed, 1 xfailed).

---

## Async Polling Patterns

Reusable `AsyncPoller` and `EventSequencer` in `shared/async/` — built from real production experience:

| Strategy | Origin | Use Case |
|---|---|---|
| TimeoutStrategy | Finix payments | Poll until SUCCEEDED/FAILED within 15s SLA |
| FixedRetryStrategy | Indeed email delivery | Fixed retries for known pipeline stages |
| ExponentialBackoffStrategy | HEAVY.AI GPU cluster HA | Avoid thundering herd during recovery |
| EventSequencer | Indeed email pipeline | Validates event ORDER and COMPLETENESS |

---

## AI Co-Pilot Workflow

```
Claude Chat    → Architecture decisions and design patterns
Claude Code    → Surgical fixes and automated test repair
InputGuard     → PHI scrubbing before every Claude API call
OutputGuard    → Code safety validation after every Claude response
AiObserver     → Cost, speed, quality metrics on every call
StalenessDetector → Flags stale tests before CI runs
```

---

## Shared Foundation

Every project inherits from `shared/` — add a new domain in hours, not weeks:

```
shared/
├── ai/            ← LLM layer — BaseTestGenerator (Template Method)
├── agent/         ← AI Agent — SelfHealingAgent (Orchestration)
├── async/         ← AsyncPoller + EventSequencer (Strategy)
├── evaluation/    ← DeepEval + ClaudeJudge (Evals)
├── guardrails/    ← InputGuard + OutputGuard (Safety)
├── observability/ ← AiObserver + drift detection (Monitoring)
├── oracle/        ← CustomerJourneyOracle (Phase 7)
├── config/        ← Singleton pattern
├── http/          ← Facade over httpx
├── assertions/    ← Fluent Interface validators
├── jira/          ← JiraNotifier Facade (Phase 6 audit trail)
├── reporting/     ← SelfHealReport builder (Phase 6 Allure output)
├── testing/       ← xfail_if_upstream: known upstream bugs (see Known issues)
└── dataprovider/  ← Factory pattern test data
```

---

## Pattern: AI Test Generator

`BaseTestGenerator` (`shared/ai/test_generator.py`) turns an API spec dict, such as `{"resource": "Patient", "endpoints": [...]}`, into pytest source code. Subclasses supply the domain prompts. The base class owns the flow:

1. `build_system_prompt()` (subclass): sets the AI persona and output rules
2. `build_prompt(spec)` (subclass): builds the user message from the spec
3. `_call_api()` (base): scrubs the prompt, calls Claude, records metrics, validates output
4. `_extract_code()` (base): strips markdown fences and returns raw Python

**Guardrails inside `_call_api()`**

- `InputGuard.scrub_prompt()` replaces PHI (names, SSNs, emails, MRNs) with tokens such as `[NAME]` before anything leaves the process
- `AiObserver` records token counts, cost and duration (`get_metrics()`)
- `OutputGuard.validate()` checks syntax, completeness, at least one `test_` function and no hardcoded secrets

**Failure case:** if Claude returns code with no `test_` function, `generate()` raises `ValueError: Generated code failed output validation: ['No test methods found ...']` and nothing is returned to write to disk.

Unit tests (`pytest tests/unit -v`) mock the Anthropic client, so they need no API key.

---

## Design Patterns

| Pattern | Applied In |
|---|---|
| Singleton | Config loaders — env vars loaded once per run |
| Facade | HTTP clients — tests never touch raw httpx |
| CRTP | Resource models — FhirResource[T], typed deserialisation |
| Factory | Test data — randomised, FHIR-compliant payloads |
| Template Method | AI generators — BaseTestGenerator skeleton |
| Fluent Interface | Validators — FhirValidator, InsuranceValidator, FintechValidator |
| Strategy | AsyncPoller — 3 interchangeable polling algorithms |
| Page Object Model | Playwright UI tests across 3 domains |
| SOLID | Applied throughout all layers |

---

## Stack

```
Python 3.13 · pytest · httpx · Playwright · Anthropic SDK
Pydantic · Faker · DeepEval · pytest-rerunfailures
GitHub Actions · Allure Reports
```

---

## Improvement Roadmap

This framework follows a quarterly improvement cycle. Each roadmap is versioned and published to show the maturity arc from one period to the next.

| Quarter | Roadmap | Focus Areas |
|---|---|---|
| Q1 2027 | [View roadmap](https://claude.ai/artifact/LRLECcaQ3PRjokMbWyXjqc) | Foundation Hardening, Observability and Intelligence, FAANG-Readiness Layer |
| Dec 2026 to Nov 2027 | [12-month plan (.docx)](docs/Framework_Improvement_Plan_2027.docx) | Six phases: foundation close-out, diagnose step, test data platform, FAANG readiness and Java parity, agent set, sustain and publish |

The roadmap documents concrete, measurable improvements: flaky test quarantine strategy, contract testing on the AI provider boundary, Cohen's kappa on judge changeovers, chaos engineering for async paths, Architecture Decision Records, and mutation testing. Each item is scoped so a FAANG staff or principal SDET can verify it was completed version-to-version.

### 12-Month Improvement Plan

Short version of the [full plan](docs/Framework_Improvement_Plan_2027.docx). Four principles govern every phase: an agent may change how a test runs but never what it expects; test data is a test asset and gets the same review as code; the framework must detect its own rot; every phase ends in a document and an article.

| Phase | Window | What gets built | Article |
|---|---|---|---|
| A. Foundation close-out | Nov 16 to Dec 15, 2026 | Flaky registry and CI job, test pyramid audit, coverage policy, nightly scheduled run, pinned model version, oasdiff provider contract | The Spreadsheet Is Not Dead |
| B. Observability and the diagnose step | Dec 2026 to Jan 2027 | LLM cost telemetry (done Dec 5), baseline versioning (done Dec 11), Cohen's kappa on judge changeover, Allure trend history, HealingPolicy merged (done Nov 29), Triage Agent (done Dec 2) | The Diagnose Step Nobody Builds |
| C. Test data platform | Jan to Feb 2027 | Three tiers (static, per run, scheduled), analyst-owned sheet columns (`enabled`, `tier`, `risk`, `owner`, `origin`), DataGuard at collection time (done Dec 9), TestDataAgent with a proposed tab and human approval (done Dec 9) | Who Guards the Test Data? and The Agent That Proposes but Never Approves |
| D. FAANG readiness and Java parity | Feb to Mar 2027 | Chaos suite, ONBOARDING.md, ADRs, k6 gates, mutation testing, Java ExcelDataProvider with Apache POI, property-based tests (Hypothesis) on loan amortisation and payments idempotency, started early on the PHI scrubber | Where Does This Test Belong? |
| E. Completing the agent set | Apr to Jun 2027 | Test Selection Agent, Regression Seed Agent, Guardrail Red-Team Agent, Ticket Retesting Agent, Q2 2027 roadmap | Every Escape Is a Seed, Attacking Your Own Guardrails, The Agent That Retests but Never Closes |
| F. Sustain and publish | Jul to Nov 2027 | Quarterly reviews, monthly dependency updates, article series to 25 to 30, book outline | |

**Agent inventory:** built: SelfHealingAgent (with a healing policy: assertion failures are refused as real bugs, and any fix that removes or changes an expectation is rejected), ExploratoryTestAgent, ClaudeJudge evaluator, HITL via JiraNotifier, TriageAgent (classifies every CI failure by root cause and routes it; only timing and schema drift may be healed), TicketRetestAgent core (started early from Phase E; reruns tests on a fixed ticket, reopens on failure, never closes). Built Dec 9 and 10: TestDataAgent (proposes rows from fixed rules or from Claude, fills expected values only where a formula exists, never writes the approved sheet). Planned: Test Selection, Regression Seed, Guardrail Red-Team (E), live JIRA wiring for the retest agent. Deliberately not built: Debate, Supervisor, Orchestrator-Subagent.

**Next review:** February 1, 2027.

---

## Published Articles

| # | Title | Topic |
|---|---|---|
| 1 | [How I Built a 73-Test AI-Powered Test Framework Across 4 Domains Using Claude](https://www.linkedin.com/pulse/how-i-built-73-test-ai-powered-test-framework-across-4-neil-marshall-oefac/) | Framework overview |
| 2 | [From Java to AI: Enterprise-Grade Test Framework Using TestNG, RestAssured, and Claude](https://www.linkedin.com/pulse/from-java-ai-how-i-built-enterprise-grade-test-using-testng-marshall-kaedc/) | Java framework |
| 3 | [Why Async Testing Is the Hardest Part of SDET Work and How I Solved It](https://www.linkedin.com/pulse/why-async-testing-hardest-part-sdet-work-how-i-solved-neil-marshall-9wbpc/) | AsyncPoller + EventSequencer |
| 4 | [AI Can Generate Tests. But Who Checks If They Are Any Good?](https://www.linkedin.com/pulse/ai-can-generate-tests-who-checks-any-good-neil-marshall-idibf/) | DeepEval evaluation |
| 5 | [The 4 Ideas Every AI Test Engineer Needs to Know in 2026](https://www.linkedin.com/pulse/4-ideas-every-ai-test-engineer-needs-know-2026-neil-marshall-agrnc/) | All 4 AI pillars |
| 6 | [How I Built PHI Guardrails Into My AI Test Pipeline](https://www.linkedin.com/pulse/how-i-built-phi-guardrails-my-ai-test-pipeline-neil-marshall-on6vc/) | InputGuard + OutputGuard |
| 7 | [Async API Testing: 5 Failure Modes Most Test Suites Miss](https://www.linkedin.com/pulse/async-api-testing-5-failure-modes-most-test-suites-miss-neil-marshall-tnbtc/) | Async failure modes |
| 8 | [AI Quality Drift: How I Used AiObserver to Catch It Before It Became a Failure](https://www.linkedin.com/pulse/ai-quality-drift-how-i-used-aiobserver-catch-before-became-marshall-0lhmc/) | AiObserver + quality drift |
| 9 | [I Built a Self-Healing Test Agent. The Hard Part Was Teaching It When Not to Heal.](https://www.linkedin.com/pulse/i-built-self-healing-test-agent-hard-part-teaching-when-neil-marshall-5z4wc/) | SelfHealingAgent + stop conditions |
| 10 | [Your API Tests Pass. Your Consumers Still Break. Here Is Why.](https://www.linkedin.com/pulse/your-api-tests-pass-consumers-still-break-here-why-neil-marshall-dtmuc/) | Contract testing and FHIR |
| 11 | [The Test Nobody Wrote: How I Built an AI Agent That Hunts for Untested Risks](https://www.linkedin.com/pulse/test-nobody-wrote-how-i-built-ai-agent-hunts-untested-neil-marshall-szt5c/) | ExploratoryTestAgent + oracle problem |
| 12 | [The Test That Writes the Next Test: Building a Truly Adaptive Exploratory Agent](https://www.linkedin.com/pulse/test-writes-next-building-truly-adaptive-exploratory-agent-marshall-uwmsc/) | Oracle grounding + adaptive loop |
| 13 | [Your Payment API Passed. Can It Survive a Retry?](https://www.linkedin.com/pulse/your-payment-api-passed-can-survive-retry-neil-marshall-nv8gc/) | Retry resilience + idempotency |
| 14 | [Your API Response Passed. What Did It Write to the Database?](https://www.linkedin.com/pulse/your-api-response-passed-what-did-write-database-neil-marshall-jdr6c/) | Database-layer testing |
| 15 | [The Database Was Correct. The Customer Still Failed.](https://www.linkedin.com/pulse/database-correct-customer-still-failed-neil-marshall-nccae/) | Customer journey oracle |
| 16 | [Every Layer Passed. The Patient Still Couldn't Schedule Their Procedure.](https://www.linkedin.com/pulse/every-layer-passed-patient-still-couldnt-schedule-neil-marshall-siz0c/) | Healthcare patient journey oracle |

---

*16 articles in this series — Last updated: October 2026*
