import json

import pytest

from onrecord.schema import EXTRACT_JSON_SCHEMA, SchemaError, load_categories, load_extracts

DEFAULT_KEYS = ["objection", "pain_point", "buying_reason", "competitor_mention", "feature_request"]


def _write(path, payload):
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_default_categories_in_order():
    assert [c.key for c in load_categories()] == DEFAULT_KEYS


def test_load_extracts_from_dir(tmp_path):
    _write(tmp_path / "a.json", {"source_id": "a", "insights": [
        {"category": "objection", "insight": "Too pricey", "quote": "q one", "theme": "price"}]})
    _write(tmp_path / "b.json", {"source_id": "b", "insights": [
        {"category": "pain_point", "insight": "Slow", "quote": "q two", "timestamp": "00:01:02"}]})
    insights = load_extracts(tmp_path, load_categories())
    assert [(i.source_id, i.category, i.theme, i.timestamp) for i in insights] == [
        ("a", "objection", "price", None),
        ("b", "pain_point", None, "00:01:02"),
    ]


def test_missing_quote_names_file_and_index(tmp_path):
    f = _write(tmp_path / "bad.json", {"source_id": "a", "insights": [
        {"category": "objection", "insight": "x", "quote": "fine"},
        {"category": "objection", "insight": "y"}]})
    with pytest.raises(SchemaError) as err:
        load_extracts(f, load_categories())
    assert "bad.json" in str(err.value)
    assert "insights[1]" in str(err.value)


def test_unknown_category_lists_allowed(tmp_path):
    f = _write(tmp_path / "bad.json", {"source_id": "a", "insights": [
        {"category": "vibes", "insight": "x", "quote": "y"}]})
    with pytest.raises(SchemaError) as err:
        load_extracts(f, load_categories())
    for key in DEFAULT_KEYS:
        assert key in str(err.value)


def test_invalid_json_is_schema_error(tmp_path):
    (tmp_path / "bad.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(SchemaError, match="bad.json"):
        load_extracts(tmp_path / "bad.json", load_categories())


def test_json_schema_required():
    assert EXTRACT_JSON_SCHEMA["required"] == ["source_id", "insights"]


def test_custom_categories_file(tmp_path):
    f = tmp_path / "cats.yaml"
    f.write_text("- key: churn_risk\n  label: Churn risk\n  description: Signs they may leave\n")
    assert [c.key for c in load_categories(f)] == ["churn_risk"]
