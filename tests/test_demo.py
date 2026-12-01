"""The bundled demo: every planted fake is caught, every real quote passes, numbers reproduce."""

import json
from dataclasses import asdict
from importlib import resources
from pathlib import Path

from onrecord.check import check_extracts
from onrecord.schema import load_categories, load_extracts
from onrecord.sources import load_sources

EXAMPLES = Path(str(resources.files("onrecord").joinpath("examples")))


def _run():
    sources = load_sources(EXAMPLES / "sources")
    insights = load_extracts(EXAMPLES / "extracts", load_categories())
    return check_extracts(sources, insights)


def test_every_planted_fake_rejected_and_every_real_quote_verified():
    planted = {(p["source_id"], p["quote"]) for p in json.loads((EXAMPLES / "planted.json").read_text("utf-8"))}
    checked, _ = _run()
    for c in checked:
        key = (c.insight.source_id, c.insight.quote)
        if key in planted:
            assert c.result.status == "rejected", key
        else:
            assert c.result.status in ("verified", "too_short"), (key, c.result.reason)
    assert len(planted) >= 6


def test_demo_reproducible():
    _, summary = _run()
    expected = json.loads((EXAMPLES / "expected_summary.json").read_text("utf-8"))
    assert asdict(summary) == expected
