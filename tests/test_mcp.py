import asyncio
import json
from importlib import resources
from pathlib import Path

import pytest

from onrecord.mcp_server import (
    build_report_tool,
    build_server,
    check_quotes,
    list_categories,
    list_sources,
)

SOURCES = {"call-1": "we were quoted almost double by the other lot, so price is way too expensive"}
EXTRACTS = [{"source_id": "call-1", "insights": [
    {"category": "objection", "insight": "Pricey", "quote": "we were quoted almost double"},
    {"category": "objection", "insight": "Pricey", "quote": "we were quoted almost triple"},
]}]
EXAMPLES = Path(str(resources.files("onrecord").joinpath("examples")))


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


def test_server_registers_four_tools_locally_and_three_over_http():
    local = {t.name for t in asyncio.run(build_server().list_tools())}
    assert local == {"check_quotes", "build_report", "list_categories", "list_sources"}
    remote = {t.name for t in asyncio.run(build_server(allow_paths=False).list_tools())}
    assert remote == {"check_quotes", "build_report", "list_categories"}


def test_remote_server_cannot_read_paths():
    tools = asyncio.run(build_server(allow_paths=False).list_tools())
    for tool in tools:
        assert "sources_dir" not in json.dumps(tool.input_schema)


def test_local_server_still_accepts_paths():
    tools = {t.name: t for t in asyncio.run(build_server().list_tools())}
    assert "sources_dir" in json.dumps(tools["check_quotes"].input_schema)


# --- tool definitions: what agents (and Glama's TDQS) read before calling a tool ----------

READ_ONLY = {"read_only_hint": True, "destructive_hint": False, "idempotent_hint": True,
             "open_world_hint": False}


def _tools(allow_paths=True):
    return {t.name: t for t in asyncio.run(build_server(allow_paths=allow_paths).list_tools())}


def test_every_parameter_is_described_in_both_modes():
    for allow_paths in (True, False):
        for tool in _tools(allow_paths).values():
            for name, prop in tool.input_schema.get("properties", {}).items():
                assert len(prop.get("description", "")) >= 20, (tool.name, name)


def test_the_flags_say_what_they_change():
    props = _tools()["check_quotes"].input_schema["properties"]
    assert "too_short" in props["strict"]["description"]
    assert "é" in props["fold_accents"]["description"]


def test_tools_are_marked_read_only_with_titles():
    for tool in _tools().values():
        assert tool.title
        assert tool.annotations is not None
        assert {k: getattr(tool.annotations, k) for k in READ_ONLY} == READ_ONLY


def test_every_tool_has_an_output_schema():
    for tool in _tools().values():
        assert tool.output_schema, tool.name


def test_descriptions_lead_with_a_verb_and_say_when_to_use_them():
    tools = _tools()
    assert tools["check_quotes"].description.startswith("Verify")
    assert tools["build_report"].description.startswith("Build")
    assert tools["list_categories"].description.startswith("List")
    assert "build_report" in tools["check_quotes"].description
    assert "check_quotes" in tools["build_report"].description
    assert "before" in tools["list_categories"].description
    for tool in tools.values():
        assert "writes nothing" in tool.description, tool.name
    assert "Same inputs as" not in tools["build_report"].description


def test_structured_results_still_match_the_schema():
    out = check_quotes(EXTRACTS, sources=SOURCES)
    assert set(out) == {"summary", "exit_code", "results"}
    assert set(out["summary"]) == {"sources", "quotes", "verified", "rejected", "too_short",
                                   "rejection_rate"}


def test_descriptions_are_clean_paragraphs():
    for tool in _tools().values():
        assert "  " not in tool.description and not tool.description.startswith((" ", "\n"))


def test_list_sources_lists_a_local_folder():
    sources = list_sources(str(EXAMPLES / "sources"))
    ids = [s["source_id"] for s in sources]
    assert ids == sorted(ids) and "call-01" in ids
    assert all(s["words"] > 0 and s["file"] for s in sources)
    assert "@" not in json.dumps(sources)


def test_list_sources_definition():
    tool = _tools()["list_sources"]
    assert tool.description.startswith("List")
    assert "check_quotes" in tool.description and "writes nothing" in tool.description
    assert tool.output_schema
