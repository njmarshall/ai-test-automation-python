"""
test_sheet_csv_copies.py
------------------------
Every analyst-owned Excel sheet has a CSV review copy, and it is up to
date. A sheet change without its readable copy fails here, so a pull
request always shows which row changed.
"""

from __future__ import annotations

import difflib
import importlib.util
from datetime import date
from pathlib import Path

import openpyxl
import pytest

pytestmark = pytest.mark.unit

_spec = importlib.util.spec_from_file_location("export_sheet_csv", Path("scripts/export_sheet_csv.py"))
exporter = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(exporter)


def test_every_committed_sheet_has_an_up_to_date_csv_copy():
    assert exporter.sheets(), "no analyst sheets found"
    stale = exporter.stale()
    assert not stale, "CSV copy missing or out of date; run python scripts/export_sheet_csv.py:\n" + \
        "\n".join(str(p) for p in stale)


def _sheet(root: Path, rows) -> Path:
    path = root / "projects" / "demo" / "data" / "demo.xlsx"
    path.parent.mkdir(parents=True)
    wb = openpyxl.Workbook()
    for row in rows:
        wb.active.append(row)
    wb.save(path)
    return path


ROWS = [["scenario_id", "amount", "enabled", "created", "note"],
        ["D-001", 100, True, date(2026, 12, 11), None],
        ["D-002", 250.5, False, date(2026, 12, 11), "has, a comma"]]


def test_csv_is_plain_and_stable(tmp_path):
    text = exporter.to_csv(_sheet(tmp_path, ROWS))
    assert text.splitlines() == [
        "scenario_id,amount,enabled,created,note",
        "D-001,100,TRUE,2026-12-11,",
        'D-002,250.5,FALSE,2026-12-11,"has, a comma"',
    ]
    assert exporter.to_csv(tmp_path / "projects/demo/data/demo.xlsx") == text   # same input, same bytes


def test_one_changed_cell_is_one_changed_line(tmp_path):
    xlsx = _sheet(tmp_path, ROWS)
    before = exporter.to_csv(xlsx).splitlines()
    wb = openpyxl.load_workbook(xlsx)
    wb.active["B3"] = 260.5
    wb.save(xlsx)
    after = exporter.to_csv(xlsx).splitlines()
    changed = [line for line in difflib.ndiff(before, after) if line[:1] in "+-"]
    assert changed == ['- D-002,250.5,FALSE,2026-12-11,"has, a comma"',
                       '+ D-002,260.5,FALSE,2026-12-11,"has, a comma"']


def test_missing_and_stale_copies_are_detected(tmp_path):
    xlsx = _sheet(tmp_path, ROWS)
    assert exporter.stale(tmp_path) == [xlsx]                  # missing
    exporter.csv_path(xlsx).write_text(exporter.to_csv(xlsx))
    assert exporter.stale(tmp_path) == []                      # fresh
    exporter.csv_path(xlsx).write_text("edited by hand\n")
    assert exporter.stale(tmp_path) == [xlsx]                  # stale


def test_excel_lock_files_are_ignored(tmp_path):
    xlsx = _sheet(tmp_path, ROWS)
    (xlsx.parent / "~$demo.xlsx").write_bytes(b"lock")
    assert exporter.sheets(tmp_path) == [xlsx]
