"""
export_sheet_csv.py
-------------------
Writes a CSV review copy next to every analyst-owned Excel sheet.

Why
---
Git stores an .xlsx as a binary file, so a pull request that changes a
scenario sheet shows only "binary file changed". The reviewer cannot see
which row or value moved. The CSV copy is plain text, so the same pull
request shows the exact line that changed.

The .xlsx stays the source of truth: the analyst edits it in Excel. The
CSV is generated from it and never edited by hand. tests/unit/
test_sheet_csv_copies.py fails if a CSV is missing or out of date, so a
sheet change cannot be merged without its readable copy.

Usage
-----
    python scripts/export_sheet_csv.py           # write or refresh every CSV copy
    python scripts/export_sheet_csv.py --check   # exit 1 if any copy is missing or stale
"""

from __future__ import annotations

import csv
import io
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any, List

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shared.dataprovider.excel_data_provider import ExcelDataProvider  # noqa: E402

DATA_GLOB = "projects/**/data/*.xlsx"


def sheets(root: Path = ROOT) -> List[Path]:
    return sorted(p for p in root.glob(DATA_GLOB) if not p.name.startswith("~$"))


def _cell(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, datetime):
        # Excel stores a typed date as midnight; show it as the date a person typed.
        return value.date().isoformat() if value.time() == datetime.min.time() else value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def to_csv(xlsx: Path) -> str:
    rows = ExcelDataProvider.load(xlsx)
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    if rows:
        header = list(rows[0].keys())
        writer.writerow(header)
        for row in rows:
            writer.writerow([_cell(row.get(col)) for col in header])
    return out.getvalue()


def csv_path(xlsx: Path) -> Path:
    return xlsx.with_suffix(".csv")


def stale(root: Path = ROOT) -> List[Path]:
    """Sheets whose CSV copy is missing or differs from the sheet."""
    out = []
    for xlsx in sheets(root):
        target = csv_path(xlsx)
        if not target.exists() or target.read_text() != to_csv(xlsx):
            out.append(xlsx)
    return out


def main(argv: List[str]) -> int:
    if "--check" in argv:
        bad = stale()
        for xlsx in bad:
            print(f"Out of date: {csv_path(xlsx).relative_to(ROOT)} (run python scripts/export_sheet_csv.py)")
        return 1 if bad else 0
    for xlsx in sheets():
        csv_path(xlsx).write_text(to_csv(xlsx))
        print(f"Wrote {csv_path(xlsx).relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
