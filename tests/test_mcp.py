import asyncio
import json
from importlib import resources
from pathlib import Path

import pytest
from receipts.mcp_server import build_report_tool, build_server, check_quotes, list_categories

SOURCES = {"call-1": "we were quoted almost double by the other lot, so price is way too expensive"}
EXTRACTS = [{"source_id": "call-1", "insights": [
    {"category": "objection", "insight": "Pricey", "quote": "we were quoted almost double"},
    {"category": "objection", "insight": "Pricey", "quote": "we were quoted almost triple"},
]}]
EXAMPLES = Path(str(resources.files("receipts").joinpath("examples")))


def test_check_quotes_inline():
    out = check_quotes(EXTRACTS, sources=SOURCES)
    assert out["summary"]["rejected"] == 1
    assert out["exit_code"] == 1
    assert [r["status"] for r in out["results"]] == ["verified", "rejected"]
    json.dumps(out)


def test_check_quotes_from_dir():
    extracts = [json.loads(p.read_text("utf-8")) for p in sorted((EXAMPLES / "extracts").glob("*.json"))]
    out = check_quotes(extracts, sources_dir=str(EXAMPLES / "sources"))
    assert out["summary"]["rejected"] == 8


def test_inline_size_limit():
    big = {"call-1": "word " * 450_000}
    with pytest.raises(ValueError, match="Input over 2 MB"):
        check_quotes(EXTRACTS, sources=big)


def test_exactly_one_source_input():
    with pytest.raises(ValueError):
        check_quotes(EXTRACTS, sources=SOURCES, sources_dir=str(EXAMPLES / "sources"))
    with pytest.raises(ValueError):
        check_quotes(EXTRACTS)


def test_build_report_tool():
    out = build_report_tool(EXTRACTS, sources=SOURCES)
    assert out["markdown"].startswith("VOICE OF CUSTOMER · 1 sources · 2 quotes checked")
    assert out["json"]["summary"]["verified"] == 1


def test_list_categories():
    assert next(c["key"] for c in list_categories()) == "objection"


def test_server_registers_three_tools():
    tools = asyncio.run(build_server().list_tools())
    assert {t.name for t in tools} == {"check_quotes", "build_report", "list_categories"}
