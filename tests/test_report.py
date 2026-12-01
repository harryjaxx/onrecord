import json

from onrecord.check import check_extracts
from onrecord.report import build_report, render_markdown
from onrecord.schema import Insight, load_categories
from onrecord.sources import Source

SOURCES = {
    "a": Source("a", "honestly the price is way too high for a team our size", "a.txt"),
    "b": Source("b", "we think the price is way too high compared with what we pay now", "b.txt"),
    "c": Source(
        "c",
        "the price is way too high and the calendar sync keeps failing every single morning",
        "c.vtt",
        cues=((0, "00:00:05"), (30, "00:00:09")),
    ),
}


def _ins(sid, quote, theme, category="objection"):
    return Insight(sid, category, f"insight from {sid}", quote, theme=theme)


INSIGHTS = [
    _ins("a", "the price is way too high", "price"),
    _ins("b", "the price is way too high compared with", "price"),
    _ins("c", "the price is way too high", "price"),
    _ins("c", "the calendar sync keeps failing", "sync"),
    _ins("b", "the price is basically free for us", "price"),  # invented
    _ins("a", "yes, definitely", "price"),  # too short
]


def _report():
    checked, summary = check_extracts(SOURCES, INSIGHTS)
    return build_report(checked, summary, load_categories(), SOURCES)


def test_ranked_by_distinct_sources():
    objection = next(c for c in _report()["categories"] if c["key"] == "objection")
    assert [g["theme"] for g in objection["groups"]] == ["price", "sync"]
    assert objection["groups"][0]["sources"] == 3


def test_headline_lines():
    lines = render_markdown(_report()).splitlines()
    assert lines[0] == "VOICE OF CUSTOMER · 3 sources · 6 quotes checked"
    assert lines[1] == "✔ 4 verified   ✘ 1 rejected (20%)   · 1 too short"


def test_rejected_section_shows_closest_passage():
    md = render_markdown(_report())
    rejected = md.split("## Rejected: not found in the source")[1]
    assert "the price is basically free for us" in rejected
    assert "closest real passage" in rejected or "no close passage" in rejected


def test_too_short_section():
    md = render_markdown(_report())
    assert "yes, definitely" in md.split("## Too short to check")[1]


def test_quotes_carry_timestamps_from_cues():
    objection = next(c for c in _report()["categories"] if c["key"] == "objection")
    sync = objection["groups"][1]["quotes"][0]
    assert sync["source_id"] == "c"
    assert sync["timestamp"] == "00:00:09"


def test_only_verified_quotes_in_category_sections():
    report = _report()
    shown = [q["quote"] for c in report["categories"] for g in c["groups"] for q in g["quotes"]]
    assert "the price is basically free for us" not in shown
    assert "yes, definitely" not in shown


def test_json_serialisable():
    json.dumps(_report())


def test_transcript_cue_time_beats_model_timestamp():
    insights = [Insight("c", "pain_point", "sync", "the calendar sync keeps failing", theme="sync",
                        timestamp="09:59:59")]
    checked, summary = check_extracts(SOURCES, insights)
    report = build_report(checked, summary, load_categories(), SOURCES)
    q = next(c for c in report["categories"] if c["key"] == "pain_point")["groups"][0]["quotes"][0]
    assert q["timestamp"] == "00:00:09"
