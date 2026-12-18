"""
shape_diff.py
-------------
Compare the SHAPE of two JSON documents and say whether the change breaks a consumer.

The shape of a document is a flat map from path to the JSON types seen there:

    {"$": "object", "$.hourly": "object", "$.hourly.time": "array",
     "$.hourly.time[]": "string", "$.hourly.temperature_2m[]": "null|number"}

Values are ignored. Only structure and types count, so two forecasts for two
different days have the same shape, and a renamed or retyped field does not.

Why code and not an AI: the question "did the structure change, and how" has
one exact answer. An AI may miss a field or invent one. Use AI after this step,
to explain who is affected and to propose fixes, never to find the difference.

Classification (what a consumer written against the OLD shape experiences):

    added       a new path. Old consumers ignore it. Additive.
    narrowed    types shrank, for example number|null became number. Additive.
    removed     a path vanished. Breaking.
    widened     types grew, for example number became number|null. Breaking:
                the consumer may now meet a value it never handled.
    changed     the types differ in another way. Breaking.

An array with no elements has no element path, so a list that used to hold
items and is now empty shows up as removed. That is deliberate: empty data is
a real change.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

BREAKING_KINDS = ("removed", "widened", "changed")


def type_name(value: Any) -> str:
    """JSON type name of a Python value. bool is checked before number."""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, (int, float)):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    raise TypeError(f"not a JSON value: {type(value).__name__}")


def _collect(into: Dict[str, Set[str]], path: str, value: Any) -> None:
    into.setdefault(path, set()).add(type_name(value))
    if isinstance(value, dict):
        for key, child in value.items():
            _collect(into, f"{path}.{key}", child)
    elif isinstance(value, list):
        for item in value:
            _collect(into, f"{path}[]", item)


def shape_of(document: Any) -> Dict[str, str]:
    """Flat, sorted map of path to the types seen there, joined with '|'."""
    collected: Dict[str, Set[str]] = {}
    _collect(collected, "$", document)
    return {path: "|".join(sorted(types)) for path, types in sorted(collected.items())}


@dataclass(frozen=True)
class ShapeChange:
    path: str
    kind: str
    old: Optional[str]
    new: Optional[str]

    def describe(self) -> str:
        if self.kind == "added":
            return f"added    {self.path} ({self.new})"
        if self.kind == "removed":
            return f"removed  {self.path} (was {self.old})"
        return f"{self.kind:<8} {self.path}: {self.old} -> {self.new}"


@dataclass
class ShapeDiff:
    changes: List[ShapeChange] = field(default_factory=list)

    @property
    def breaking(self) -> List[ShapeChange]:
        return [c for c in self.changes if c.kind in BREAKING_KINDS]

    @property
    def additive(self) -> List[ShapeChange]:
        return [c for c in self.changes if c.kind not in BREAKING_KINDS]

    @property
    def verdict(self) -> str:
        """identical, additive or breaking."""
        if self.breaking:
            return "breaking"
        return "additive" if self.changes else "identical"

    def summary(self) -> str:
        if not self.changes:
            return "identical"
        return "\n".join([self.verdict] + [f"  {c.describe()}" for c in self.changes])


def compare_shapes(old: Dict[str, str], new: Dict[str, str]) -> ShapeDiff:
    """Diff two shapes as a consumer written against `old` would see `new`."""
    changes: List[ShapeChange] = []
    for path in sorted(set(old) | set(new)):
        before, after = old.get(path), new.get(path)
        if before is None:
            changes.append(ShapeChange(path, "added", None, after))
        elif after is None:
            changes.append(ShapeChange(path, "removed", before, None))
        elif before != after:
            b, a = set(before.split("|")), set(after.split("|"))
            kind = "widened" if b < a else "narrowed" if a < b else "changed"
            changes.append(ShapeChange(path, kind, before, after))
    return ShapeDiff(changes)


def compare_documents(old_doc: Any, new_doc: Any) -> ShapeDiff:
    return compare_shapes(shape_of(old_doc), shape_of(new_doc))


# ── snapshots on disk ────────────────────────────────────────────────────────

def save_snapshot(path: Path, shape: Dict[str, str], *, source: str, request: Dict[str, Any],
                  recorded_on: Optional[str] = None) -> None:
    """Write a shape with metadata. `source` is 'recorded' or 'synthetic'."""
    body = {"meta": {"source": source, "recorded_on": recorded_on or date.today().isoformat(),
                     "request": request},
            "shape": shape}
    Path(path).write_text(json.dumps(body, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def load_snapshot(path: Path) -> Tuple[Dict[str, str], Dict[str, Any]]:
    """Return (shape, meta)."""
    body = json.loads(Path(path).read_text(encoding="utf-8"))
    return body["shape"], body["meta"]
