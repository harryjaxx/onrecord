"""The extract format and the insight categories: one definition, used everywhere."""

from __future__ import annotations

import json
from dataclasses import dataclass
from importlib import resources
from pathlib import Path

import yaml


class SchemaError(ValueError):
    """An extract or categories file is malformed."""


@dataclass(frozen=True)
class Category:
    key: str
    label: str
    description: str


@dataclass(frozen=True)
class Insight:
    source_id: str
    category: str
    insight: str
    quote: str
    theme: str | None = None
    timestamp: str | None = None


EXTRACT_JSON_SCHEMA: dict = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "onrecord extract",
    "description": "Insights pulled from one source. Every quote must be copied verbatim.",
    "type": "object",
    "required": ["source_id", "insights"],
    "properties": {
        "source_id": {"type": "string", "description": "File stem, or CSV row id."},
        "insights": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["category", "insight", "quote"],
                "properties": {
                    "category": {"type": "string", "description": "A key from categories.yaml."},
                    "insight": {"type": "string", "description": "One-line summary in your words."},
                    "quote": {
                        "type": "string",
                        "description": "Verbatim from the source. '…' to skip words, "
                        "[brackets] for corrections. Never paraphrase.",
                    },
                    "theme": {"type": "string", "description": "Short label to group by."},
                    "timestamp": {"type": "string", "description": "HH:MM:SS if known."},
                },
            },
        },
    },
}

_REQUIRED = ("category", "insight", "quote")


def load_categories(path: Path | None = None) -> list[Category]:
    """Load categories from ``path``, or the bundled defaults."""
    if path is None:
        raw = resources.files("onrecord").joinpath("categories.yaml").read_text(encoding="utf-8")
        where = "bundled categories.yaml"
    else:
        try:
            raw = Path(path).read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError) as exc:
            raise SchemaError(f"{path}: cannot read categories file ({exc})") from exc
        where = str(path)
    try:
        data = yaml.safe_load(raw)
        return [Category(str(c["key"]), str(c["label"]), str(c["description"])) for c in data]
    except (yaml.YAMLError, TypeError, KeyError) as exc:
        raise SchemaError(f"{where}: each category needs key, label and description") from exc


def _parse_file(path: Path, allowed: set[str]) -> list[Insight]:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SchemaError(f"{path.name}: not valid JSON ({exc})") from exc
    return _parse_data(data, path.name, allowed)


def _parse_data(data: object, where: str, allowed: set[str]) -> list[Insight]:
    if not isinstance(data, dict) or not isinstance(data.get("source_id"), str):
        raise SchemaError(f"{where}: needs a string 'source_id'")
    if not isinstance(data.get("insights"), list):
        raise SchemaError(f"{where}: needs an 'insights' list")
    insights = []
    for n, item in enumerate(data["insights"]):
        loc = f"{where} insights[{n}]"
        if not isinstance(item, dict):
            raise SchemaError(f"{loc}: must be an object")
        missing = [k for k in _REQUIRED if not isinstance(item.get(k), str)]
        if missing:
            raise SchemaError(f"{loc}: missing or non-string {', '.join(missing)}")
        if item["category"] not in allowed:
            raise SchemaError(
                f"{loc}: unknown category '{item['category']}' "
                f"(allowed: {', '.join(sorted(allowed))})"
            )
        insights.append(
            Insight(
                source_id=data["source_id"],
                category=item["category"],
                insight=item["insight"],
                quote=item["quote"],
                theme=item.get("theme") or None,
                timestamp=item.get("timestamp") or None,
            )
        )
    return insights



def parse_extract(
    data: dict, categories: list[Category], where: str = "inline"
) -> list[Insight]:
    """Validate one extract object (the JSON a file would hold) into insights."""
    return _parse_data(data, where, {c.key for c in categories})


def load_extracts(path: Path, categories: list[Category]) -> list[Insight]:
    """Load one extract file, or every *.json file in a directory (sorted by name)."""
    path = Path(path)
    if path.is_dir():
        files = sorted(p for p in path.iterdir() if p.suffix.lower() == ".json")
    else:
        files = [path]
    allowed = {c.key for c in categories}
    return [insight for f in files for insight in _parse_file(f, allowed)]
