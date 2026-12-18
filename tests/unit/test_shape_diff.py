"""
test_shape_diff.py
------------------
Structure diff of JSON documents (shared/contract/shape_diff.py). Pure logic, no network.
"""

from __future__ import annotations

import pytest

from shared.contract.shape_diff import (
    compare_documents, compare_shapes, load_snapshot, save_snapshot, shape_of, type_name,
)

pytestmark = pytest.mark.unit


def test_type_names_check_bool_before_number():
    assert [type_name(v) for v in (None, True, 1, 1.5, "x", [], {})] == \
        ["null", "boolean", "number", "number", "string", "array", "object"]
    with pytest.raises(TypeError):
        type_name(object())


def test_shape_lists_every_path_with_its_types():
    doc = {"a": 1, "b": {"c": "x", "d": [1, None, 2.5]}, "e": []}
    assert shape_of(doc) == {
        "$": "object", "$.a": "number", "$.b": "object", "$.b.c": "string",
        "$.b.d": "array", "$.b.d[]": "null|number", "$.e": "array",
    }


def test_objects_inside_arrays_are_merged_into_one_element_shape():
    shape = shape_of({"rows": [{"id": 1}, {"id": 2, "tag": "x"}]})
    assert shape["$.rows[]"] == "object" and shape["$.rows[].id"] == "number" and shape["$.rows[].tag"] == "string"


def test_values_do_not_matter_only_structure():
    assert compare_documents({"t": [1, 2, 3]}, {"t": [9.5, 8, 7, 6]}).verdict == "identical"


def test_a_new_field_is_additive():
    diff = compare_documents({"a": 1}, {"a": 1, "b": "x"})
    assert diff.verdict == "additive" and [(c.path, c.kind) for c in diff.changes] == [("$.b", "added")]


def test_a_removed_field_is_breaking():
    diff = compare_documents({"a": 1, "b": 2}, {"a": 1})
    assert diff.verdict == "breaking" and diff.breaking[0].kind == "removed" and diff.breaking[0].old == "number"


def test_a_field_that_can_now_be_null_is_breaking_but_the_reverse_is_not():
    widened = compare_documents({"t": [1, 2]}, {"t": [1, None]})
    assert widened.verdict == "breaking" and widened.breaking[0].kind == "widened"
    narrowed = compare_documents({"t": [1, None]}, {"t": [1, 2]})
    assert narrowed.verdict == "additive" and narrowed.additive[0].kind == "narrowed"


def test_a_retyped_field_is_breaking():
    diff = compare_documents({"id": 1}, {"id": "1"})
    assert diff.verdict == "breaking" and diff.breaking[0].kind == "changed"
    assert diff.breaking[0].old == "number" and diff.breaking[0].new == "string"


def test_a_list_that_became_empty_loses_its_element_path():
    diff = compare_documents({"rows": [1]}, {"rows": []})
    assert diff.verdict == "breaking" and diff.breaking[0].path == "$.rows[]"


def test_mixed_changes_report_breaking_when_any_is_breaking():
    diff = compare_documents({"a": 1, "b": 1}, {"a": 1, "c": 1})
    assert diff.verdict == "breaking" and len(diff.breaking) == 1 and len(diff.additive) == 1


def test_summary_names_each_change():
    text = compare_documents({"a": 1, "b": 1}, {"a": "x", "c": 1}).summary()
    assert text.splitlines()[0] == "breaking"
    assert "removed  $.b (was number)" in text and "added    $.c (number)" in text and "$.a: number -> string" in text
    assert compare_shapes({}, {}).summary() == "identical"


def test_snapshot_round_trip(tmp_path):
    path = tmp_path / "snap.json"
    shape = shape_of({"a": [1, None]})
    save_snapshot(path, shape, source="recorded", request={"q": 1}, recorded_on="2026-12-17")
    loaded, meta = load_snapshot(path)
    assert loaded == shape
    assert meta == {"source": "recorded", "recorded_on": "2026-12-17", "request": {"q": 1}}
