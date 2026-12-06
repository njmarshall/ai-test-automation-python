"""
test_llm_cost.py
----------------
Unit tests for LLM cost telemetry. No network: token counts are given.
"""

from __future__ import annotations

import json
from decimal import Decimal
from types import SimpleNamespace

import pytest

import shared.evaluation.fhir_test_evaluator as evaluator
from shared.observability.ai_observer import AiObserver
from shared.observability.llm_cost import LEDGER, PRICES, CostLedger, cost_usd

pytestmark = pytest.mark.unit


def test_cost_is_exact_per_million_tokens():
    # 1,000 in at $3/M + 500 out at $15/M = 0.003 + 0.0075
    assert cost_usd("claude-sonnet-4-6", 1000, 500) == Decimal("0.0105")


def test_unknown_model_is_unpriced_never_guessed():
    assert cost_usd("claude-future-9", 1000, 500) is None
    assert cost_usd(None, 1000, 500) is None


def test_report_totals_group_by_test_and_flag_unpriced():
    ledger = CostLedger()
    ledger.current_test = "t.py::test_a"
    ledger.record("gen", "claude-sonnet-4-6", 1000, 500)
    ledger.record("gen", "claude-sonnet-4-6", 1000, 500)
    ledger.current_test = "t.py::test_b"
    ledger.record("judge", "claude-future-9", 10, 10)
    r = ledger.report()
    assert r["total_calls"] == 3
    assert r["total_cost_usd"] == "0.0210"
    assert r["unpriced_models"] == ["claude-future-9"]
    assert r["by_test"]["t.py::test_a"] == {"calls": 2, "input_tokens": 2000, "output_tokens": 1000, "cost_usd": "0.0210"}
    assert list(r["by_test"])[0] == "t.py::test_a"   # most expensive first
    assert r["calls"][2]["cost_usd"] is None


def test_write_skips_empty_runs_and_writes_json(tmp_path, monkeypatch):
    monkeypatch.delenv("PYTEST_XDIST_WORKER", raising=False)
    ledger = CostLedger()
    assert ledger.write(tmp_path / "r.json") is None
    ledger.record("gen", "claude-sonnet-4-6", 1, 1)
    path = ledger.write(tmp_path / "out" / "r.json")
    assert json.loads(path.read_text())["total_calls"] == 1


def test_parallel_workers_write_separate_files(tmp_path, monkeypatch):
    monkeypatch.setenv("PYTEST_XDIST_WORKER", "gw1")
    ledger = CostLedger()
    ledger.record("gen", "claude-sonnet-4-6", 1, 1)
    assert ledger.write(tmp_path / "r.json").name == "r-gw1.json"


def test_observer_prices_by_model_and_tags_the_current_test(monkeypatch):
    monkeypatch.setattr(LEDGER, "calls", [])
    monkeypatch.setattr(LEDGER, "current_test", "t.py::test_x")
    obs = AiObserver()
    with obs.observe("gen") as o:
        o.record_tokens(input_tokens=1000, output_tokens=500, model="claude-sonnet-4-6")
    assert obs.get_records()[0]["model"] == "claude-sonnet-4-6"
    assert obs.total_cost_usd == pytest.approx(0.0105)
    assert LEDGER.calls[0].test == "t.py::test_x"


def test_observer_with_unpriced_model_reports_zero_and_flags_it(monkeypatch):
    monkeypatch.setattr(LEDGER, "calls", [])
    obs = AiObserver()
    with obs.observe("gen") as o:
        o.record_tokens(input_tokens=1000, output_tokens=500, model="claude-future-9")
    assert obs.total_cost_usd == 0.0
    assert LEDGER.report()["unpriced_models"] == ["claude-future-9"]


def test_claude_judge_calls_are_now_measured(monkeypatch):
    # Before December 5, 2026 the DeepEval judge's calls were invisible.
    monkeypatch.setattr(LEDGER, "calls", [])
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    judge = evaluator.ClaudeJudge()
    fake = SimpleNamespace(content=[SimpleNamespace(text="score: 0.9")],
                           usage=SimpleNamespace(input_tokens=2000, output_tokens=100))
    monkeypatch.setattr(judge.client.messages, "create", lambda **kw: fake)
    assert judge.generate("rate this test") == "score: 0.9"
    assert LEDGER.calls[0].call_name == "claude_judge"
    assert LEDGER.calls[0].model in PRICES
