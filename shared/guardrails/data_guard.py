"""
data_guard.py
-------------
DataGuard: validates analyst-owned test data before any test runs.

The Guardrails pillar already protects what goes INTO a model (InputGuard)
and what comes OUT of it (OutputGuard). DataGuard protects what goes into
the tests: the Excel scenario sheets that business analysts own.

Why
---
In November the first loan sheet had 5 wrong expected payments out of 7,
typed from a calculator that rounded differently. The tests failed with
confusing assertion messages, and an engineer had to work out that the
sheet, not the code, was wrong. DataGuard catches that at load time and
names the row, the column and the fix, in words an analyst can act on.

What it checks
--------------
Columns : every required column present; an unknown column is an error,
          with a "did you mean" hint, because a typo in a header silently
          turns a column into missing data.
Cells   : type, range, allowed values, and format (pattern) per column.
Rows    : cross-field rules, such as "a DENIED row needs a denial reason"
          or "the expected payment must equal the formula's result".
Sheet   : scenario ids unique; no cell that looks like real personal data
          (SSN, MRN, phone, email), checked with InputGuard. The error
          names the kind of data but never repeats the value.

Rows are reported by their Excel row number (header is row 1), so an
analyst can go straight to the cell.

Usage
-----
    _SCENARIOS = DataGuard(LOAN_SCHEMA).load("projects/fintech/api/data/loan_scenarios.xlsx")

load() raises DataGuardError listing every problem at once, so a bad
sheet fails at collection, before any test runs.
"""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence

from shared.dataprovider.excel_data_provider import ExcelDataProvider
from shared.guardrails.input_guard import InputGuard

RowRule = Callable[[Dict[str, Any]], Optional[str]]


@dataclass(frozen=True)
class Column:
    name: str
    kind: str = "str"                 # str | int | decimal | date | enum | bool
    required: bool = True
    minimum: Optional[Decimal] = None
    maximum: Optional[Decimal] = None
    pattern: Optional[str] = None     # full-match regex for str values
    choices: Sequence[str] = ()       # for enum
    hint: str = ""                    # what a valid value looks like, for the analyst


@dataclass(frozen=True)
class SheetSchema:
    name: str
    columns: Sequence[Column]
    row_rules: Sequence[RowRule] = ()
    id_column: str = "scenario_id"


@dataclass(frozen=True)
class Issue:
    row: Optional[int]                # Excel row number; None for sheet-level issues
    scenario_id: Optional[str]
    column: Optional[str]
    message: str

    def __str__(self) -> str:
        where = "sheet" if self.row is None else f"row {self.row}"
        if self.scenario_id:
            where += f" ({self.scenario_id})"
        if self.column:
            where += f", column '{self.column}'"
        return f"{where}: {self.message}"


class DataGuardError(ValueError):
    def __init__(self, sheet: str, issues: List[Issue]) -> None:
        self.issues = issues
        lines = [f"DataGuard: {len(issues)} problem(s) in {sheet}. Fix the sheet; no tests were run."]
        lines += [f"  - {i}" for i in issues]
        super().__init__("\n".join(lines))


def _blank(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def to_decimal(value: Any) -> Decimal:
    if isinstance(value, bool):
        raise InvalidOperation
    return Decimal(str(value).strip())


class DataGuard:
    def __init__(self, schema: SheetSchema, guard: Optional[InputGuard] = None) -> None:
        self.schema = schema
        self.guard = guard or InputGuard()

    def load(self, path: str | Path) -> List[Dict[str, Any]]:
        rows = ExcelDataProvider.load(path)
        self.validate(rows, raise_on_error=True, source=str(path))
        return rows

    def validate(self, rows: List[Dict[str, Any]], *, raise_on_error: bool = False,
                 source: Optional[str] = None) -> List[Issue]:
        issues: List[Issue] = []
        issues += self._check_columns(rows)
        missing = {i.column for i in issues if i.message.startswith("required column")}
        seen: Dict[str, int] = {}
        for index, row in enumerate(rows):
            excel_row = index + 2
            sid = row.get(self.schema.id_column)
            sid = str(sid).strip() if not _blank(sid) else None
            for col in self.schema.columns:
                if col.name in missing:
                    continue
                msg = self._check_cell(col, row.get(col.name))
                if msg:
                    issues.append(Issue(excel_row, sid, col.name, msg))
            for name, value in row.items():
                if isinstance(value, str) and value.strip():
                    found = self.guard.scrub_with_report(value).items_found
                    if found:
                        issues.append(Issue(excel_row, sid, name,
                                            f"looks like real personal data ({', '.join(found)}); "
                                            "test data must be synthetic"))
            if sid:
                if sid in seen:
                    issues.append(Issue(excel_row, sid, self.schema.id_column,
                                        f"duplicate id, also used on row {seen[sid]}"))
                else:
                    seen[sid] = excel_row
            cell_errors = any(i.row == excel_row for i in issues)
            # Cross-field rules run only on rows whose cells are valid, and only when every
            # required column exists; otherwise one missing column becomes a crash per row.
            for rule in self.schema.row_rules:
                # Rules marked always_run (they read only safe .get() fields) run even on
                # rows with cell errors, so the most useful message is never hidden.
                if (cell_errors or missing) and not getattr(rule, "always_run", False):
                    continue
                msg = rule(row)
                if msg:
                    issues.append(Issue(excel_row, sid, None, msg))
        if raise_on_error and issues:
            raise DataGuardError(source or self.schema.name, issues)
        return issues

    def _check_columns(self, rows: List[Dict[str, Any]]) -> List[Issue]:
        if not rows:
            return [Issue(None, None, None, "sheet has no data rows")]
        present = list(rows[0].keys())
        known = [c.name for c in self.schema.columns]
        issues = []
        for col in self.schema.columns:
            if col.name not in present and col.required:
                issues.append(Issue(None, None, col.name, "required column is missing"))
        for name in present:
            if name not in known:
                close = difflib.get_close_matches(name, known, n=1, cutoff=0.75)
                hint = f" (did you mean '{close[0]}'?)" if close else ""
                issues.append(Issue(None, None, name, f"unexpected column{hint}"))
        return issues

    @staticmethod
    def _check_cell(col: Column, value: Any) -> Optional[str]:
        hint = f" Expected {col.hint}." if col.hint else ""
        if _blank(value):
            return f"is empty but required.{hint}" if col.required else None
        if col.kind in ("int", "decimal"):
            try:
                number = to_decimal(value)
            except (InvalidOperation, ValueError):
                return f"'{value}' is not a number.{hint}"
            if col.kind == "int" and number != number.to_integral_value():
                return f"{value} must be a whole number.{hint}"
            if col.minimum is not None and number < col.minimum:
                return f"{value} is below the minimum {col.minimum}.{hint}"
            if col.maximum is not None and number > col.maximum:
                return f"{value} is above the maximum {col.maximum}.{hint}"
            return None
        if col.kind == "bool":
            if parse_bool(value) is None:
                return f"'{value}' is not yes or no.{hint}"
            return None
        if col.kind == "date":
            if isinstance(value, (date, datetime)):
                return None
            try:
                date.fromisoformat(str(value).strip())
            except ValueError:
                return f"'{value}' is not a date like 2026-11-16.{hint}"
            return None
        text = str(value).strip()
        if col.kind == "enum" and text not in col.choices:
            return f"'{text}' is not one of {', '.join(col.choices)}."
        if col.pattern and not re.fullmatch(col.pattern, text):
            return f"'{text}' has the wrong format.{hint}"
        return None


_TRUE = {"true", "yes", "y", "1"}
_FALSE = {"false", "no", "n", "0"}


def parse_bool(value: Any) -> Optional[bool]:
    """Excel gives True/False; analysts also type yes/no. Anything else is None."""
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    return True if text in _TRUE else False if text in _FALSE else None


def as_date(value: Any) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value).strip())


def reviewed_after_created(row: Dict[str, Any]) -> Optional[str]:
    if _blank(row.get("created_date")) or _blank(row.get("last_reviewed")):
        return None
    if as_date(row["last_reviewed"]) < as_date(row["created_date"]):
        return "last_reviewed is earlier than created_date"
    return None


def human_approved(row: Dict[str, Any]) -> Optional[str]:
    """An approved sheet may not hold rows the TestDataAgent proposed and no human took over."""
    origin = str(row.get("origin") or "")
    owner = str(row.get("owner") or "").strip()
    if origin.startswith("Proposed by TestDataAgent") or owner == "UNASSIGNED":
        return ("row was proposed by TestDataAgent and not yet approved: a human must review it, "
                "set owner to their name and replace origin before it joins the approved sheet")
    return None


# Analyst controls: switch a scenario off, choose its run tier, rate its risk.
SELECTION = (
    Column("enabled", "bool", hint="yes or no"),
    Column("tier", "enum", choices=("smoke", "regression", "full")),
    Column("risk", "enum", choices=("high", "medium", "low")),
)

human_approved.always_run = True  # type: ignore[attr-defined]


PROVENANCE = (
    Column("origin", hint="where the scenario came from, e.g. 'Synthetic' or a ticket id"),
    Column("owner", hint="the person who owns this row"),
    Column("created_date", "date", hint="a date like 2026-11-16"),
    Column("last_reviewed", "date", hint="a date like 2026-11-16"),
)
