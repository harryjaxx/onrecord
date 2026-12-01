"""Build the voice-of-customer report from verified quotes only."""

from __future__ import annotations

from dataclasses import asdict

from .check import CheckedInsight, RunSummary
from .schema import Category
from .sources import Source, timestamp_at

QUOTES_PER_GROUP = 3


def headline(summary: RunSummary) -> list[str]:
    return [
        f"VOICE OF CUSTOMER · {summary.sources} sources · {summary.quotes} quotes checked",
        (f"✔ {summary.verified} verified   ✘ {summary.rejected} rejected "
        f"({summary.rejection_rate:.0%})   · {summary.too_short} too short"),
    ]


def _timestamp(item: CheckedInsight, sources: dict[str, Source]) -> str | None:
    """The transcript's own cue time wins; the agent's timestamp is only a fallback."""
    source = sources.get(item.insight.source_id)
    if source is not None and source.cues and item.result.spans:
        return timestamp_at(source, item.result.spans[0][0])
    return item.insight.timestamp


def _pick_quotes(items: list[CheckedInsight]) -> list[CheckedInsight]:
    """Up to QUOTES_PER_GROUP quotes, one per source first, longest first."""
    ordered = sorted(items, key=lambda c: -len(c.insight.quote))
    picked, seen = [], set()
    for item in ordered:
        if item.insight.source_id not in seen:
            picked.append(item)
            seen.add(item.insight.source_id)
    picked += [item for item in ordered if item not in picked]
    return picked[:QUOTES_PER_GROUP]


def build_report(
    checked: list[CheckedInsight],
    summary: RunSummary,
    categories: list[Category],
    sources: dict[str, Source],
) -> dict:
    """A JSON-serialisable report. Category sections hold verified quotes only."""
    verified = [c for c in checked if c.result.status == "verified"]
    sections = []
    for category in categories:
        groups: dict[str | None, list[CheckedInsight]] = {}
        for item in verified:
            if item.insight.category == category.key:
                groups.setdefault(item.insight.theme, []).append(item)
        ranked = sorted(
            groups.items(),
            key=lambda kv: (-len({c.insight.source_id for c in kv[1]}), kv[0] or "￿"),
        )
        sections.append(
            {
                "key": category.key,
                "label": category.label,
                "groups": [
                    {
                        "theme": theme,
                        "sources": len({c.insight.source_id for c in items}),
                        "quotes": [
                            {
                                "quote": c.insight.quote,
                                "insight": c.insight.insight,
                                "source_id": c.insight.source_id,
                                "timestamp": _timestamp(c, sources),
                            }
                            for c in _pick_quotes(items)
                        ],
                    }
                    for theme, items in ranked
                ],
            }
        )
    return {
        "headline": headline(summary),
        "summary": asdict(summary),
        "categories": sections,
        "rejected": [
            {
                "source_id": c.insight.source_id,
                "quote": c.insight.quote,
                "reason": c.result.reason,
                "closest": c.result.closest,
                "similarity": c.result.similarity,
            }
            for c in checked
            if c.result.status == "rejected"
        ],
        "too_short": [
            {"source_id": c.insight.source_id, "quote": c.insight.quote, "reason": c.result.reason}
            for c in checked
            if c.result.status == "too_short"
        ],
    }


def render_markdown(report: dict) -> str:
    lines = list(report["headline"]) + [""]
    for section in report["categories"]:
        lines += [f"## {section['label']}", ""]
        if not section["groups"]:
            lines += ["_None found._", ""]
            continue
        for rank, group in enumerate(section["groups"], start=1):
            title = group["theme"] or "Other"
            noun = "source" if group["sources"] == 1 else "sources"
            lines += [f"### {rank}. {title} · {group['sources']} {noun}", ""]
            for q in group["quotes"]:
                where = q["source_id"] + (f" · {q['timestamp']}" if q["timestamp"] else "")
                lines.append(f"- {q['insight']}: \"{q['quote']}\" ({where}) ✔")
            lines.append("")
    lines += ["## Rejected: not found in the source", ""]
    if not report["rejected"]:
        lines += ["_None._", ""]
    for r in report["rejected"]:
        lines.append(f"- {r['source_id']}: \"{r['quote']}\" ({r['reason']})")
        if r["closest"]:
            lines.append(f"  - closest real passage: \"{r['closest']}\"")
        else:
            lines.append("  - no close passage")
    lines += ["", "## Too short to check", ""]
    if not report["too_short"]:
        lines += ["_None._", ""]
    for t in report["too_short"]:
        lines.append(f"- {t['source_id']}: \"{t['quote']}\"")
    return "\n".join(lines).rstrip() + "\n"
