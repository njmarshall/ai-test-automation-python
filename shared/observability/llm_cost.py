"""
llm_cost.py
-----------
LLM cost telemetry: what every Claude call in a test run cost, and which
test made it.

Why
---
Before December 5, 2026 the framework priced calls with one hard-coded
rate and kept the numbers in memory only. The DeepEval judge, the largest
LLM spender in CI, was not measured at all. Now every observed call lands
in a run-wide ledger, tagged with its model and the test that made it, and
the run ends with reports/llm-cost-report.json for comparison across runs.
A test whose token spend doubles with no code change is a drift signal.

Pricing rule
------------
Prices are per million tokens, per exact model id. A model missing from
PRICES is reported as UNPRICED (cost None), never priced at a guessed
rate: a wrong number is worse than a visible gap. Update PRICES in the
same commit that changes the pinned model in shared/config/models.py.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# USD per 1,000,000 tokens: (input, output). Verify against Anthropic's
# published pricing when adding a model.
PRICES: Dict[str, Tuple[Decimal, Decimal]] = {
    "claude-sonnet-4-6": (Decimal("3.00"), Decimal("15.00")),
}


def cost_usd(model: Optional[str], input_tokens: int, output_tokens: int) -> Optional[Decimal]:
    """Exact cost in USD, or None when the model has no published price here."""
    if model not in PRICES:
        return None
    price_in, price_out = PRICES[model]
    return (Decimal(input_tokens) * price_in + Decimal(output_tokens) * price_out) / Decimal(1_000_000)


@dataclass
class CallCost:
    test: str
    call_name: str
    model: Optional[str]
    input_tokens: int
    output_tokens: int
    cost_usd: Optional[str]   # Decimal as a string, so JSON keeps every digit
    timestamp: str


class CostLedger:
    """Collects every observed LLM call in this process."""

    def __init__(self) -> None:
        self.calls: List[CallCost] = []
        self.current_test: str = "(outside a test)"

    def record(self, call_name: str, model: Optional[str], input_tokens: int, output_tokens: int) -> Optional[Decimal]:
        cost = cost_usd(model, input_tokens, output_tokens)
        self.calls.append(CallCost(
            test=self.current_test, call_name=call_name, model=model,
            input_tokens=input_tokens, output_tokens=output_tokens,
            cost_usd=None if cost is None else str(cost),
            timestamp=datetime.now(timezone.utc).isoformat(),
        ))
        return cost

    def report(self) -> dict:
        priced = [Decimal(c.cost_usd) for c in self.calls if c.cost_usd is not None]
        by_test: Dict[str, dict] = {}
        for c in self.calls:
            t = by_test.setdefault(c.test, {"calls": 0, "input_tokens": 0, "output_tokens": 0, "cost_usd": Decimal(0)})
            t["calls"] += 1
            t["input_tokens"] += c.input_tokens
            t["output_tokens"] += c.output_tokens
            if c.cost_usd is not None:
                t["cost_usd"] += Decimal(c.cost_usd)
        for t in by_test.values():
            t["cost_usd"] = str(t["cost_usd"])
        unpriced = sorted({c.model or "(unknown)" for c in self.calls if c.cost_usd is None})
        return {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "total_calls": len(self.calls),
            "total_input_tokens": sum(c.input_tokens for c in self.calls),
            "total_output_tokens": sum(c.output_tokens for c in self.calls),
            "total_cost_usd": str(sum(priced, Decimal(0))),
            "unpriced_models": unpriced,
            "by_test": dict(sorted(by_test.items(), key=lambda kv: -Decimal(kv[1]["cost_usd"]))),
            "calls": [asdict(c) for c in self.calls],
        }

    def write(self, path: str | Path) -> Optional[Path]:
        """Write the report; returns the path, or None when no LLM call was made."""
        if not self.calls:
            return None
        path = Path(path)
        worker = os.environ.get("PYTEST_XDIST_WORKER")
        if worker:
            path = path.with_name(f"{path.stem}-{worker}{path.suffix}")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.report(), indent=2))
        return path


LEDGER = CostLedger()
