"""
triage_agent.py
---------------
Triage Agent: reads a CI run's JUnit XML and answers, for every failure,
"what kind of failure is this, and who should act?"

Why it exists
-------------
A red CI run is not one problem. On November 29 the healing policy began
refusing every assertion failure as a real bug. A sample of 95 real
failures (live-API tests run on a machine with no internet) showed why
that rule needs a diagnose step in front of it:

    90  httpx.ProxyError: host is not on the allow list   -> environment
     2  ANTHROPIC_API_KEY not set                          -> missing secret
     1  Playwright browser executable missing              -> tooling
     2  AssertionError: assert 0 == 201                    -> environment

The last two look like real bugs. They are not: the performance harness
received no HTTP response, recorded the status as 0, and the assertion
fired on that. Status 0 means "no response", never "the API said no".

Design
------
1. Rules first. Ordered, deterministic, free. Each returns a category and
   the evidence it matched, so a human can check the call.
2. Group failures by a normalised message, so 90 proxy failures read as
   one root cause, not 90 alarms.
3. A model classifier (Claude) is consulted only for failures no rule
   explains. The message is PHI scrubbed first, and any label outside the
   allowed categories becomes UNKNOWN. The model can never invent a category.
4. Routing: only TIMING and SCHEMA_DRIFT may go to SelfHealingAgent.
   REAL_BUG goes to developers. ENVIRONMENT, MISSING_CONFIG and TOOLING
   go to whoever owns CI, because no test change can fix them.

12-month plan: Phase B, Triage Agent.
"""

from __future__ import annotations

import json
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter, OrderedDict
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Iterable, List, Optional, Protocol, Sequence

from shared.guardrails.input_guard import InputGuard


class Category(Enum):
    REAL_BUG = "real_bug"
    ENVIRONMENT = "environment"
    MISSING_CONFIG = "missing_config"
    TOOLING = "tooling"
    TIMING = "timing"
    SCHEMA_DRIFT = "schema_drift"
    KNOWN_FLAKY = "known_flaky"
    UNKNOWN = "unknown"


ROUTE = {
    Category.REAL_BUG: "developers: the system returned something the test did not expect",
    Category.ENVIRONMENT: "CI owner: network, proxy, DNS or a sandbox that did not answer",
    Category.MISSING_CONFIG: "CI owner: a secret or environment variable is missing, invalid or expired",
    Category.TOOLING: "CI owner: a dependency or browser is missing from the runner",
    Category.TIMING: "self-healing agent may try (timeouts, polling strategy)",
    Category.SCHEMA_DRIFT: "self-healing agent may try (renamed or missing field)",
    Category.KNOWN_FLAKY: "owner in tests/flaky_registry.json",
    Category.UNKNOWN: "a human: no rule or model could classify it",
}
HEALABLE = frozenset({Category.TIMING, Category.SCHEMA_DRIFT})


@dataclass(frozen=True)
class Failure:
    nodeid: str
    kind: str          # failure | error
    message: str
    detail: str = ""


@dataclass(frozen=True)
class Diagnosis:
    failure: Failure
    category: Category
    evidence: str
    source: str        # rule name, "model", or "none"

    @property
    def healable(self) -> bool:
        return self.category in HEALABLE


# Ordered rules: (name, category, pattern). First match wins.
# Environment and config come BEFORE assertions on purpose: an assertion
# that fired because no response arrived is an environment failure.
_RULES = [
    ("no_http_response", Category.ENVIRONMENT,
     re.compile(r"\bstatus(?:_code)?=0\b|failed with 0\b|\bassert 0 == [1-5]\d\d\b")),
    ("proxy_or_network", Category.ENVIRONMENT,
     re.compile(r"ProxyError|ConnectError|ConnectionRefused|Connection refused|Name or service not known|"
                r"getaddrinfo failed|Temporary failure in name resolution|Network is unreachable|"
                r"not on the allow list|SSLError|RemoteDisconnected|ConnectionResetError", re.I)),
    # An invalid or revoked credential is a run-level config problem. Matched on
    # credential-specific text only, never on a bare 401: an API under test that
    # wrongly returns 401 is a real bug. Found December 2, 2026: CI's Anthropic
    # key went invalid, and a flaky-registry test hid it behind 4 retries.
    ("invalid_credentials", Category.MISSING_CONFIG,
     re.compile(r"AuthenticationError|authentication_error|invalid[ _-]x-api-key|invalid[ _-]api[ _-]key|"
                r"API key (?:is )?(?:invalid|expired|revoked)", re.I)),
    ("missing_secret", Category.MISSING_CONFIG,
     re.compile(r"\b[A-Z][A-Z0-9_]*(?:KEY|TOKEN|SECRET|PASSWORD)\b[^\n]{0,40}\bnot set\b|"
                r"environment variable [^\n]{0,60} (?:not set|missing)", re.I)),
    ("missing_tooling", Category.TOOLING,
     re.compile(r"BrowserType\.launch|Executable doesn't exist|playwright install|"
                r"ModuleNotFoundError|No module named|command not found", re.I)),
    ("timeout", Category.TIMING,
     re.compile(r"ReadTimeout|ConnectTimeout|TimeoutError|PollingTimeoutError|timed out|Timeout >", re.I)),
    ("schema_drift", Category.SCHEMA_DRIFT,
     re.compile(r"^KeyError|\bKeyError:|ValidationError|field '?[\w.]+'? not found|missing required field", re.I | re.M)),
    ("assertion", Category.REAL_BUG,
     re.compile(r"AssertionError|\bexpected\b.*\bgot\b", re.I | re.S)),
]


class ModelClassifier(Protocol):
    def classify(self, scrubbed_message: str, allowed: Sequence[str]) -> str: ...


_SETUP_WRAPPER = re.compile(r'^failed on (?:setup|teardown) with "(.*)"$', re.S)
RUN_LEVEL = frozenset({Category.ENVIRONMENT, Category.MISSING_CONFIG, Category.TOOLING})


def normalise(message: str) -> str:
    """Collapse numbers, ids and quoted values so one root cause groups together."""
    text = (message or "").strip().splitlines()[0] if message else ""
    wrapped = _SETUP_WRAPPER.match(text)
    if wrapped:  # pytest wraps fixture errors; group them with the same error in a test body
        text = wrapped.group(1)
    text = re.sub(r"0x[0-9a-f]+", "<hex>", text, flags=re.I)
    text = re.sub(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", "<id>", text, flags=re.I)
    text = re.sub(r"'[^']*'|\"[^\"]*\"", "<str>", text)
    text = re.sub(r"\d+(\.\d+)?", "<n>", text)
    return text[:160]


def load_junit(paths: Iterable[str | Path]) -> List[Failure]:
    failures: List[Failure] = []
    for path in paths:
        for tc in ET.parse(path).iter("testcase"):
            for child in tc:
                if child.tag in ("failure", "error"):
                    nodeid = _nodeid(tc.get("classname", ""), tc.get("name", ""))
                    failures.append(Failure(nodeid, child.tag, child.get("message") or "", child.text or ""))
    return failures


def _nodeid(classname: str, name: str) -> str:
    """'pkg.mod.TestClass' + 'test_x' -> 'pkg/mod.py::TestClass::test_x' (pasteable into pytest)."""
    if not classname:
        return name
    parts = classname.split(".")
    i = next((k for k, part in enumerate(parts) if part[:1].isupper()), len(parts))
    module = "/".join(parts[:i]) + ".py"
    return "::".join([module, *parts[i:], name])


def load_flaky_registry(path: str | Path = "tests/flaky_registry.json") -> set:
    p = Path(path)
    if not p.exists():
        return set()
    return {e["nodeid"].split("::")[-1] for e in json.loads(p.read_text()).get("entries", [])}


class TriageAgent:
    def __init__(self, model: Optional[ModelClassifier] = None,
                 flaky_tests: Optional[set] = None, guard: Optional[InputGuard] = None) -> None:
        self.model = model
        self.flaky_tests = flaky_tests if flaky_tests is not None else load_flaky_registry()
        self.guard = guard or InputGuard()

    def diagnose(self, f: Failure) -> Diagnosis:
        haystack = f"{f.message}\n{f.detail}"
        ruled = None
        for name, category, pattern in _RULES:
            m = pattern.search(haystack)
            if m:
                ruled = Diagnosis(f, category, m.group(0)[:120], name)
                break
        # Run-level causes (network, secrets, tooling) are facts about the run and win.
        # A known-flaky label must never hide them.
        if ruled is not None and ruled.category in RUN_LEVEL:
            return ruled
        if f.nodeid.split("::")[-1] in self.flaky_tests:
            return Diagnosis(f, Category.KNOWN_FLAKY, "listed in tests/flaky_registry.json", "flaky_registry")
        if ruled is not None:
            return ruled
        if self.model is not None:
            allowed = [c.value for c in Category if c is not Category.KNOWN_FLAKY]
            label = self.model.classify(self.guard.scrub(haystack[:2000]), allowed)
            try:
                category = Category(label)
            except ValueError:
                category = Category.UNKNOWN  # the model may not invent categories
            if category is Category.KNOWN_FLAKY:
                category = Category.UNKNOWN
            return Diagnosis(f, category, f"model label: {label!r}", "model")
        return Diagnosis(f, Category.UNKNOWN, "no rule matched", "none")

    def triage(self, failures: Sequence[Failure]) -> "TriageReport":
        return TriageReport([self.diagnose(f) for f in failures])


@dataclass
class TriageReport:
    diagnoses: List[Diagnosis] = field(default_factory=list)

    def counts(self) -> Counter:
        return Counter(d.category for d in self.diagnoses)

    def groups(self) -> "OrderedDict[tuple, List[Diagnosis]]":
        grouped: "OrderedDict[tuple, List[Diagnosis]]" = OrderedDict()
        for d in self.diagnoses:
            grouped.setdefault((d.category, normalise(d.failure.message)), []).append(d)
        return OrderedDict(sorted(grouped.items(), key=lambda kv: -len(kv[1])))

    @property
    def real_bugs(self) -> List[Diagnosis]:
        return [d for d in self.diagnoses if d.category is Category.REAL_BUG]

    def to_markdown(self) -> str:
        total = len(self.diagnoses)
        if not total:
            return "## Triage\n\nNo failures."
        lines = ["## Triage", "", f"{total} failures, {len(self.groups())} distinct root causes.", "",
                 "| Category | Failures | Who acts |", "|---|---|---|"]
        for cat, n in self.counts().most_common():
            lines.append(f"| {cat.value} | {n} | {ROUTE[cat]} |")
        lines += ["", "### Root causes, largest first", ""]
        for (cat, key), items in self.groups().items():
            lines.append(f"- **{len(items)} x {cat.value}** ({items[0].source}): `{key}`")
            lines.append(f"  - e.g. `{items[0].failure.nodeid}`")
        lines += ["", "Only timing and schema_drift failures may be sent to the self-healing agent. "
                      "A real_bug is never healed."]
        return "\n".join(lines)


def main(argv: Sequence[str]) -> int:
    paths = [a for a in argv if a.endswith(".xml")]
    if not paths:
        print("usage: python -m shared.agent.triage_agent report.xml [more.xml ...]")
        return 2
    report = TriageAgent().triage(load_junit(paths))
    print(report.to_markdown())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
