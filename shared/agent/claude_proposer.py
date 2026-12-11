"""
claude_proposer.py
------------------
A Proposer for TestDataAgent that asks Claude for scenario ideas.

Fixed rules find the edges a person already thought of (smallest amount,
longest term). Claude can suggest the combinations nobody wrote down: a
large loan at a very short term, a plan and procedure pair that real
payers argue about. That is the creative part.

The safety part does not move, and it does not depend on Claude:

  The AI proposes, the formula decides, the human approves.

- Claude is asked for INPUT columns only. Anything else it returns (an
  expected payment, a decision, a risk rating, an owner) is dropped here,
  and TestDataAgent overwrites those columns again regardless of the
  proposer: expected values come from the formula or stay blank, rows
  start disabled and UNASSIGNED.
- Every proposal goes through DataGuard, so an out-of-range idea is
  reported, not trusted.
- The prompt is PHI scrubbed (InputGuard) before it leaves the machine,
  and each call is recorded by AiObserver for cost telemetry.
- A reply that is not a JSON list of objects produces no rows and a
  clear reason, never a crash.

Usage
-----
    plan = replace(PLANS["loan"], proposer=ClaudeProposer(PLANS["loan"], count=5))
    proposal = TestDataAgent(plan).propose(approved_rows)
"""

from __future__ import annotations

import json
import os
import re
from typing import Any, Callable, Dict, List, Optional, Tuple

from shared.config.models import GENERATOR_MODEL
from shared.guardrails.data_guard import PROVENANCE, SELECTION
from shared.guardrails.input_guard import InputGuard
from shared.observability.ai_observer import AiObserver

# (prompt) -> (reply text, input tokens, output tokens)
Completion = Callable[[str], Tuple[str, int, int]]

_FENCE = re.compile(r"```(?:json)?\s*\n(.*?)```", re.DOTALL)
_NEVER_FROM_MODEL = {c.name for c in (*PROVENANCE, *SELECTION)} | {"scenario_id", "notes"}


def anthropic_completion(prompt: str) -> Tuple[str, int, int]:
    """Real Claude call. Raises if no API key is set, so a silent empty run cannot pass."""
    import anthropic

    api_key = os.getenv("ANTHROPIC_API_KEY", "")
    if not api_key:
        raise RuntimeError("ANTHROPIC_API_KEY not set: ClaudeProposer cannot call Claude")
    message = anthropic.Anthropic(api_key=api_key).messages.create(
        model=GENERATOR_MODEL, max_tokens=2048, messages=[{"role": "user", "content": prompt}])
    return message.content[0].text, message.usage.input_tokens, message.usage.output_tokens


class ClaudeProposer:
    def __init__(self, plan, count: int = 5, complete: Optional[Completion] = None,
                 observer: Optional[AiObserver] = None, guard: Optional[InputGuard] = None) -> None:
        self.plan = plan
        self.count = count
        self.complete = complete or anthropic_completion
        self.observer = observer or AiObserver()
        self.guard = guard or InputGuard()
        self.allowed = [c.name for c in plan.schema.columns
                        if c.name not in _NEVER_FROM_MODEL and c.name not in plan.expected_columns]
        self.last_reason: Optional[str] = None
        self.dropped_keys: List[str] = []

    def build_prompt(self, approved: List[Dict[str, Any]]) -> str:
        cols = {c.name: c for c in self.plan.schema.columns}
        rules = "\n".join(
            f"- {name}: {cols[name].kind}"
            + (f", one of {', '.join(cols[name].choices)}" if cols[name].choices else "")
            + (f", {cols[name].hint}" if cols[name].hint else "")
            for name in self.allowed)
        existing = [{k: r.get(k) for k in self.allowed} for r in approved]
        prompt = (
            f"You help a QA analyst extend the test scenario sheet '{self.plan.schema.name}'.\n"
            f"Propose {self.count} NEW scenarios that the existing rows do not cover: realistic edge "
            "cases and combinations a senior tester would worry about.\n\n"
            f"Columns you may fill, and nothing else:\n{rules}\n\n"
            "Do NOT include expected results, decisions, ids, owners, risk ratings or notes: "
            "a formula or a human decides those.\n\n"
            f"Existing scenarios (inputs only):\n{json.dumps(existing, default=str)}\n\n"
            "Reply with ONLY a JSON array of objects using exactly those column names."
        )
        return self.guard.scrub(prompt)

    def parse(self, text: str) -> List[Dict[str, Any]]:
        match = _FENCE.search(text or "")
        body = match.group(1) if match else (text or "")
        try:
            data = json.loads(body)
        except json.JSONDecodeError:
            self.last_reason = "Claude's reply was not valid JSON; no rows proposed"
            return []
        if not isinstance(data, list) or not all(isinstance(r, dict) for r in data):
            self.last_reason = "Claude's reply was not a JSON list of objects; no rows proposed"
            return []
        rows = []
        for raw in data[: self.count]:
            self.dropped_keys += sorted(k for k in raw if k not in self.allowed)
            row = {k: raw[k] for k in self.allowed if k in raw}
            if all(row.get(k) not in (None, "") for k in self.plan.input_columns):
                rows.append(row)
        return rows

    def propose(self, approved: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        self.last_reason, self.dropped_keys = None, []
        prompt = self.build_prompt(approved)
        with self.observer.observe("test_data_proposal") as obs:
            text, tokens_in, tokens_out = self.complete(prompt)
            obs.record_tokens(input_tokens=tokens_in, output_tokens=tokens_out)
        return self.parse(text)
