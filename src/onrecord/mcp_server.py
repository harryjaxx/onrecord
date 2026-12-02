"""onrecord as an MCP server: stdio for local apps, streamable HTTP for remote ones."""

from __future__ import annotations

import argparse
import inspect
import json
import unicodedata
from dataclasses import asdict
from pathlib import Path
from typing import Annotated, Any

from .check import check_extracts, exit_code
from .match import MatchConfig
from .report import build_report, render_markdown
from .schema import load_categories, parse_extract
from .sources import Source, load_sources

try:
    from pydantic import Field
except ImportError:  # pragma: no cover - without the MCP extra, main() says how to install it

    def Field(**_kwargs: Any) -> None:
        return None


try:  # pydantic needs typing_extensions' TypedDict before Python 3.12
    from typing_extensions import TypedDict
except ImportError:  # pragma: no cover
    from typing import TypedDict

MAX_INLINE_BYTES = 2 * 1024 * 1024
READ_ONLY = {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True,
             "openWorldHint": False}

Extracts = Annotated[list[dict], Field(description=(
    'Extract objects, one per source: {"source_id": str, "insights": [{"category": str, '
    '"insight": str, "quote": str, "theme"?: str, "timestamp"?: str}]}. "quote" must be copied '
    "verbatim from that source; categories come from list_categories."
))]
Sources = Annotated[dict[str, str] | None, Field(description=(
    "The full source texts (transcripts, reviews, interview notes) keyed by source_id. Pass "
    "this or sources_dir, not both. Up to 2 MB in total."
))]
SourcesRequired = Annotated[dict[str, str], Field(description=(
    "The full source texts (transcripts, reviews, interview notes) keyed by source_id, up to "
    "2 MB in total."
))]
SourcesDir = Annotated[str | None, Field(description=(
    "A local folder of .txt, .md, .vtt, .srt or .csv source files, each named by its "
    "source_id. Pass this or sources, not both. The folder is only read."
))]
SourcesDirRequired = Annotated[str, Field(description=(
    "A local folder of .txt, .md, .vtt, .srt or .csv source files; each file (or CSV row) is "
    "one source. The folder is only read."
))]
Strict = Annotated[bool, Field(description=(
    "Also fail (exit_code 1) when a quote is too_short to verify (under four words), not only "
    "when one is rejected. Default false."
))]
FoldAccents = Annotated[bool, Field(description=(
    "Treat accented and plain letters as the same (é matches e) when matching, for sources "
    "with inconsistent accents. Default false: accents must match."
))]


class Summary(TypedDict):
    sources: int
    quotes: int
    verified: int
    rejected: int
    too_short: int
    rejection_rate: float


class QuoteVerdict(TypedDict):
    source_id: str
    category: str
    insight: str
    quote: str
    theme: str | None
    timestamp: str | None
    status: str
    spans: list[list[int]]
    reason: str | None
    closest: str | None
    similarity: float | None


class CheckResult(TypedDict):
    summary: Summary
    exit_code: int
    results: list[QuoteVerdict]


class ReportResult(TypedDict):
    markdown: str
    json: dict[str, Any]


class SourceInfo(TypedDict):
    source_id: str
    file: str
    words: int


class CategoryInfo(TypedDict):
    key: str
    label: str
    description: str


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
    extracts: Extracts,
    sources: Sources = None,
    sources_dir: SourcesDir = None,
    strict: Strict = False,
    fold_accents: FoldAccents = False,
) -> CheckResult:
    """Verify every quote in the extracts, word for word, against its own source.

    Call it after extracting insights and before showing any quote: a quote it rejects was
    not found in its source and must not be presented. Reads the sources only and writes
    nothing. Returns a verdict per quote (verified, rejected or too_short) with the closest
    real passage for each rejected one, totals, and exit_code (0 all verified, 1 any
    rejected). For the written-up findings, call build_report next."""
    checked, summary, _, _ = _prepare(extracts, sources, sources_dir, fold_accents)
    return {
        "summary": asdict(summary),
        "exit_code": exit_code(summary, strict=strict),
        "results": [{**asdict(c.insight), **asdict(c.result)} for c in checked],
    }


def build_report_tool(
    extracts: Extracts,
    sources: Sources = None,
    sources_dir: SourcesDir = None,
    fold_accents: FoldAccents = False,
) -> ReportResult:
    """Build the voice-of-customer report from verified quotes only.

    Use it when the user wants the findings written up: insights are grouped by category
    and theme, and any quote check_quotes would reject is left out and listed separately.
    Call check_quotes instead when you only need the verdicts. Reads the sources only and
    writes nothing. Returns {"markdown": the report as Markdown, "json": the same report as
    data}."""
    checked, summary, categories, loaded = _prepare(extracts, sources, sources_dir, fold_accents)
    report = build_report(checked, summary, categories, loaded)
    return {"markdown": render_markdown(report), "json": report}


def list_categories() -> list[CategoryInfo]:
    """List the insight categories an extract may use, each with what it means.

    Call it before extracting insights, so every quote is filed under a valid category
    (objections, pain points, buying reasons, competitor mentions, feature requests and
    more). Takes no inputs, always returns the same list, and writes nothing."""
    return [asdict(c) for c in load_categories()]


def list_sources(sources_dir: SourcesDirRequired) -> list[SourceInfo]:
    """List the sources in a local folder: each one's source_id, file and length in words.

    Call it first when the user points at a folder of transcripts, reviews or interview
    notes, so every extract uses a real source_id; then pass the same folder to check_quotes
    or build_report as sources_dir. Reads the folder only and writes nothing; returns IDs
    and word counts, never the text."""
    loaded = load_sources(Path(sources_dir))
    return [
        {"source_id": sid, "file": Path(src.path).name, "words": len(src.text.split())}
        for sid, src in sorted(loaded.items())
    ]


def check_quotes_remote(
    extracts: Extracts,
    sources: SourcesRequired,
    strict: Strict = False,
    fold_accents: FoldAccents = False,
) -> CheckResult:
    """Verify every quote in the extracts, word for word, against its own source.

    Call it after extracting insights and before showing any quote: a quote it rejects was
    not found in its source and must not be presented. Takes the sources inline and writes
    nothing. Returns a verdict per quote (verified, rejected or too_short) with the closest
    real passage for each rejected one, totals, and exit_code (0 all verified, 1 any
    rejected). For the written-up findings, call build_report next."""
    return check_quotes(extracts, sources=sources, strict=strict, fold_accents=fold_accents)


def build_report_remote(
    extracts: Extracts, sources: SourcesRequired, fold_accents: FoldAccents = False
) -> ReportResult:
    """Build the voice-of-customer report from verified quotes only.

    Use it when the user wants the findings written up: insights are grouped by category
    and theme, and any quote check_quotes would reject is left out and listed separately.
    Call check_quotes instead when you only need the verdicts. Takes the sources inline and
    writes nothing. Returns {"markdown": the report as Markdown, "json": the same report as
    data}."""
    return build_report_tool(extracts, sources=sources, fold_accents=fold_accents)


def _describe(fn) -> str:
    """The docstring as clean paragraphs: what MCP clients show an agent."""
    paragraphs = inspect.cleandoc(fn.__doc__ or "").split("\n\n")
    return "\n\n".join(" ".join(p.split()) for p in paragraphs)


def build_server(allow_paths: bool = True):
    """allow_paths=False (HTTP mode) removes every parameter that reads the server's disk."""
    from mcp.server.mcpserver import MCPServer

    server = MCPServer(
        "onrecord",
        instructions=(
            "Voice-of-customer extraction with verified quotes. Extract insights with quotes "
            "copied verbatim, then call check_quotes; never present a quote it rejects."
        ),
    )
    from mcp.types import ToolAnnotations

    read_only = ToolAnnotations(**READ_ONLY)
    tools = [
        (check_quotes if allow_paths else check_quotes_remote, "check_quotes",
         "Check quotes against their sources"),
        (build_report_tool if allow_paths else build_report_remote, "build_report",
         "Build the voice-of-customer report"),
        (list_categories, "list_categories", "List insight categories"),
    ]
    if allow_paths:
        tools.append((list_sources, "list_sources", "List the sources in a folder"))
    for fn, name, title in tools:
        server.add_tool(fn, name=name, title=title, description=_describe(fn),
                        annotations=read_only)
    return server


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="onrecord-mcp", description="onrecord MCP server")
    parser.add_argument("--http", action="store_true", help="Serve streamable HTTP, not stdio")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)
    try:
        server = build_server(allow_paths=not args.http)
    except ImportError:  # pragma: no cover
        parser.exit(2, 'onrecord-mcp needs the MCP extra: pip install "onrecord[mcp]"\n')
    if args.http:
        server.run(transport="streamable-http", host=args.host, port=args.port)
    else:
        server.run()


if __name__ == "__main__":  # pragma: no cover
    main()
