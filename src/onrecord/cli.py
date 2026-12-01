"""onrecord command-line tool."""

from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import asdict
from importlib import resources
from pathlib import Path

from . import __version__
from .check import check_extracts, exit_code
from .match import MatchConfig
from .report import build_report, headline, render_markdown
from .schema import EXTRACT_JSON_SCHEMA, SchemaError, load_categories, load_extracts
from .sources import SourceError, load_sources


def _inputs(p: argparse.ArgumentParser) -> None:
    p.add_argument("sources", type=Path, help="Source file or folder (.txt .md .vtt .srt .csv)")
    p.add_argument("extracts", type=Path, help="Extract JSON file or folder")
    p.add_argument("--categories", type=Path, help="Custom categories YAML")
    p.add_argument("--min-words", type=int, default=MatchConfig.min_words)
    p.add_argument("--min-chars", type=int, default=MatchConfig.min_chars_unspaced,
                   help="Minimum characters for scripts written without spaces")
    p.add_argument("--max-gap", type=int, default=MatchConfig.max_gap,
                   help="Max characters between elided spans")
    p.add_argument("--fold-accents", action="store_true", help="Treat é and e as the same")
    p.add_argument("--csv-id-col", default="id")
    p.add_argument("--csv-text-col", default="text")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="onrecord",
        description="Voice-of-customer insights where every quote is checked against its source.",
    )
    parser.add_argument("--version", action="version", version=f"onrecord {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check", help="Verify every quote; exit 1 if any is rejected")
    _inputs(check)
    check.add_argument("--out", type=Path, help="Write per-quote results as JSON")
    check.add_argument("--strict", action="store_true", help="Also fail on too-short quotes")
    check.add_argument("--max-rejection-rate", type=float,
                       help="Pass while the rejection rate is at or below this (0-1)")

    report = sub.add_parser("report", help="Build the report from verified quotes only")
    _inputs(report)
    report.add_argument("--out", type=Path, help="Write Markdown here (default: stdout)")
    report.add_argument("--json", type=Path, help="Also write the report as JSON")

    sub.add_parser("demo", help="Run on the bundled sample calls")
    sub.add_parser("mcp", help="Run the MCP server (same as onrecord-mcp; needs onrecord[mcp])")
    sub.add_parser("schema", help="Print the extract JSON Schema")
    return parser


def _run(args: argparse.Namespace):
    cfg = MatchConfig(
        min_words=args.min_words,
        min_chars_unspaced=args.min_chars,
        max_gap=args.max_gap,
        fold_accents=args.fold_accents,
    )
    categories = load_categories(args.categories)
    sources = load_sources(args.sources, csv_id_col=args.csv_id_col, csv_text_col=args.csv_text_col)
    for source in sources.values():
        if not source.text.strip():
            print(f"onrecord: warning: source '{source.id}' has no text", file=sys.stderr)
    insights = load_extracts(args.extracts, categories)
    if not insights:
        raise SchemaError(f"no quotes found in {args.extracts}: nothing was checked")
    checked, summary = check_extracts(sources, insights, cfg)
    return checked, summary, categories, sources


def _results_json(checked, summary) -> dict:
    return {
        "summary": asdict(summary),
        "results": [
            {**asdict(c.insight), **{k: v for k, v in asdict(c.result).items()}} for c in checked
        ],
    }


def _demo_args() -> argparse.Namespace:
    root = Path(str(resources.files("onrecord").joinpath("examples")))
    return _parser().parse_args(["report", str(root / "sources"), str(root / "extracts")])


def _main(argv: list[str] | None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["mcp"]:  # `uvx onrecord mcp`, the form the MCP Registry runs
        from . import mcp_server

        mcp_server.main(argv[1:])
        return 0
    args = _parser().parse_args(argv)
    try:
        if args.command == "schema":
            print(json.dumps(EXTRACT_JSON_SCHEMA, indent=2, ensure_ascii=False))
            return 0
        if args.command == "demo":
            args = _demo_args()
        checked, summary, categories, sources = _run(args)
    except (SchemaError, SourceError) as exc:
        print(f"onrecord: error: {exc}", file=sys.stderr)
        return 2

    if args.command == "check":
        if args.out:
            args.out.write_text(json.dumps(_results_json(checked, summary), indent=2,
                                           ensure_ascii=False), encoding="utf-8")
        print("\n".join(headline(summary)))
        return exit_code(summary, strict=args.strict, max_rejection_rate=args.max_rejection_rate)

    report = build_report(checked, summary, categories, sources)
    markdown = render_markdown(report)
    if args.json:
        args.json.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    if args.out:
        args.out.write_text(markdown, encoding="utf-8")
        print("\n".join(report["headline"]))
    else:
        print(markdown, end="")
    return 0


def main(argv: list[str] | None = None) -> int:
    try:
        code = _main(argv)
        sys.stdout.flush()
        return code
    except BrokenPipeError:  # e.g. `onrecord demo | head`: the reader left early, not an error
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
