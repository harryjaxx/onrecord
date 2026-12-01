"""receipts as an MCP server: stdio for local apps, streamable HTTP for remote ones."""

from __future__ import annotations

import argparse
import json
import unicodedata
from dataclasses import asdict
from pathlib import Path

from .check import check_extracts, exit_code
from .match import MatchConfig
from .report import build_report, render_markdown
from .schema import load_categories, parse_extract
from .sources import Source, load_sources

MAX_INLINE_BYTES = 2 * 1024 * 1024


def _prepare(
    extracts: list[dict],
    sources: dict[str, str] | None,
    sources_dir: str | None,
    fold_accents: bool,
):
    if (sources is None) == (sources_dir is None):
        raise ValueError("Pass exactly one of 'sources' (inline text) or 'sources_dir' (a path)")
    payload = json.dumps({"sources": sources or {}, "extracts": extracts}, ensure_ascii=False)
    if len(payload.encode("utf-8")) > MAX_INLINE_BYTES:
        raise ValueError("Input over 2 MB: pass sources_dir (local use) or split the batch")
    if sources is not None:
        loaded = {
            sid: Source(sid, unicodedata.normalize("NFC", text), f"inline:{sid}")
            for sid, text in sources.items()
        }
    else:
        loaded = load_sources(Path(sources_dir))
    categories = load_categories()
    insights = [
        insight
        for n, extract in enumerate(extracts)
        for insight in parse_extract(extract, categories, where=f"extracts[{n}]")
    ]
    checked, summary = check_extracts(loaded, insights, MatchConfig(fold_accents=fold_accents))
    return checked, summary, categories, loaded


def check_quotes(
    extracts: list[dict],
    sources: dict[str, str] | None = None,
    sources_dir: str | None = None,
    strict: bool = False,
    fold_accents: bool = False,
) -> dict:
    """Verify every quote in the extracts against its own source, word for word.

    extracts: extract objects, each {"source_id": str, "insights": [{"category", "insight",
    "quote", "theme"?, "timestamp"?}]}. sources: {source_id: full text} for remote use, or
    sources_dir: a local folder of .txt/.md/.vtt/.srt/.csv files. Returns per-quote status
    (verified / rejected / too_short), the closest real passage for rejected quotes, a summary,
    and exit_code (0 = pass, 1 = some quote was rejected)."""
    checked, summary, _, _ = _prepare(extracts, sources, sources_dir, fold_accents)
    return {
        "summary": asdict(summary),
        "exit_code": exit_code(summary, strict=strict),
        "results": [{**asdict(c.insight), **asdict(c.result)} for c in checked],
    }


def build_report_tool(
    extracts: list[dict],
    sources: dict[str, str] | None = None,
    sources_dir: str | None = None,
    fold_accents: bool = False,
) -> dict:
    """Build the voice-of-customer report from verified quotes only. Same inputs as
    check_quotes. Returns {"markdown": str, "json": dict}."""
    checked, summary, categories, loaded = _prepare(extracts, sources, sources_dir, fold_accents)
    report = build_report(checked, summary, categories, loaded)
    return {"markdown": render_markdown(report), "json": report}


def list_categories() -> list[dict]:
    """The insight categories extracts may use, with what each one means."""
    return [asdict(c) for c in load_categories()]


def check_quotes_remote(
    extracts: list[dict],
    sources: dict[str, str],
    strict: bool = False,
    fold_accents: bool = False,
) -> dict:
    """Verify every quote in the extracts against its own source, word for word.

    extracts: extract objects, each {"source_id": str, "insights": [{"category", "insight",
    "quote", "theme"?, "timestamp"?}]}. sources: {source_id: full text}. Returns per-quote
    status (verified / rejected / too_short), the closest real passage for rejected quotes, a
    summary, and exit_code (0 = pass, 1 = some quote was rejected)."""
    return check_quotes(extracts, sources=sources, strict=strict, fold_accents=fold_accents)


def build_report_remote(
    extracts: list[dict], sources: dict[str, str], fold_accents: bool = False
) -> dict:
    """Build the voice-of-customer report from verified quotes only. Same inputs as
    check_quotes. Returns {"markdown": str, "json": dict}."""
    return build_report_tool(extracts, sources=sources, fold_accents=fold_accents)


def build_server(allow_paths: bool = True):
    """allow_paths=False (HTTP mode) removes every parameter that reads the server's disk."""
    from mcp.server.mcpserver import MCPServer

    server = MCPServer(
        "receipts",
        instructions=(
            "Voice-of-customer extraction with verified quotes. Extract insights with quotes "
            "copied verbatim, then call check_quotes; never present a quote it rejects."
        ),
    )
    server.add_tool(check_quotes if allow_paths else check_quotes_remote, name="check_quotes")
    server.add_tool(
        build_report_tool if allow_paths else build_report_remote, name="build_report"
    )
    server.add_tool(list_categories, name="list_categories")
    return server


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="receipts-mcp", description="receipts MCP server")
    parser.add_argument("--http", action="store_true", help="Serve streamable HTTP, not stdio")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)
    try:
        server = build_server(allow_paths=not args.http)
    except ImportError:  # pragma: no cover
        parser.exit(2, 'receipts-mcp needs the MCP extra: pip install "voc-receipts[mcp]"\n')
    if args.http:
        server.run(transport="streamable-http", host=args.host, port=args.port)
    else:
        server.run()


if __name__ == "__main__":  # pragma: no cover
    main()
