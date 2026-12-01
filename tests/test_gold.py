"""Gold set: hand-labelled quotes against the bundled sample sources. Exact, deterministic."""

import json
from importlib import resources
from pathlib import Path

import pytest

from onrecord.match import verify
from onrecord.sources import load_sources

EXAMPLES = Path(str(resources.files("onrecord").joinpath("examples")))
SOURCES = load_sources(EXAMPLES / "sources")
GOLD = [
    json.loads(line)
    for line in (Path(__file__).parent / "gold" / "gold.jsonl").read_text("utf-8").splitlines()
    if line.strip()
]


def test_gold_is_big_and_balanced():
    counts = {s: sum(g["expected"] == s for g in GOLD) for s in ("verified", "rejected", "too_short")}
    assert len(GOLD) >= 60
    assert counts["rejected"] >= 15
    assert counts["too_short"] >= 5
    assert len({g["why"] for g in GOLD}) == len(GOLD)


@pytest.mark.parametrize("case", GOLD, ids=[g["why"] for g in GOLD])
def test_gold(case):
    assert verify(case["quote"], SOURCES[case["source_id"]].text).status == case["expected"]
