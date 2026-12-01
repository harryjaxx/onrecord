"""Fill the README demo block and docs/assets/demo.svg from a real `receipts demo` run.

Run after changing the sample data: python scripts/render_demo.py
The tests fail if the README drifts from what the demo actually prints.
"""

from __future__ import annotations

from html import escape
from importlib import resources
from pathlib import Path

from receipts.check import check_extracts
from receipts.report import build_report
from receipts.schema import load_categories, load_extracts
from receipts.sources import load_sources

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = Path(str(resources.files("receipts").joinpath("examples")))


def _report() -> dict:
    sources = load_sources(EXAMPLES / "sources")
    categories = load_categories()
    checked, summary = check_extracts(sources, load_extracts(EXAMPLES / "extracts", categories))
    return build_report(checked, summary, categories, sources)


def headline() -> str:
    """The exact text between the README's demo markers."""
    lines = _report()["headline"]
    return "\n```text\n" + "\n".join(lines) + "\n```\n"


def _clip(text: str, width: int = 86) -> str:
    return text if len(text) <= width else text[: width - 1] + "…"


def demo_svg() -> str:
    report = _report()
    rows: list[tuple[str, str]] = [("#8A8F98", "$ receipts demo"), ("", "")]
    rows += [("#F7F8F8", report["headline"][0]), ("#B4B9FF", report["headline"][1]), ("", "")]
    objections = next(c for c in report["categories"] if c["key"] == "objection")
    top = objections["groups"][0]
    rows.append(("#22D3EE", f"OBJECTIONS · 1. {top['theme']} · {top['sources']} sources"))
    for q in top["quotes"][:2]:
        rows.append(("#D6D9DF", _clip(f'  ✔ "{q["quote"]}"  {q["source_id"]}')))
    rows += [("", ""), ("#FF6B81", "REJECTED: not found in the source")]
    for r in report["rejected"][:3]:
        rows.append(("#D6D9DF", _clip(f'  ✘ {r["source_id"]}: "{r["quote"]}"')))
        if r["closest"]:
            rows.append(("#8A8F98", _clip(f'    closest real passage: "{r["closest"]}"')))
    line_h, top_pad, width = 22, 64, 960
    height = top_pad + line_h * len(rows) + 24
    text = "".join(
        f'<text x="28" y="{top_pad + i * line_h}" fill="{color}">{escape(line)}</text>'
        for i, (color, line) in enumerate(rows)
        if line
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" '
        f'height="{height}" role="img" aria-label="receipts demo output: '
        f'{escape(report["headline"][1])}">'
        "<style>text{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;"
        "font-size:14px;white-space:pre}</style>"
        f'<rect width="{width}" height="{height}" rx="14" fill="#0B0C10"/>'
        f'<rect x=".5" y=".5" width="{width - 1}" height="{height - 1}" rx="13.5" fill="none" '
        'stroke="#FFFFFF" stroke-opacity=".12"/>'
        '<circle cx="24" cy="22" r="6" fill="#FF5F57"/><circle cx="44" cy="22" r="6" '
        'fill="#FEBC2E"/><circle cx="64" cy="22" r="6" fill="#28C840"/>'
        f"{text}</svg>\n"
    )


def main() -> None:
    readme = ROOT / "README.md"
    text = readme.read_text("utf-8")
    start, end = "<!-- demo:start -->", "<!-- demo:end -->"
    before, rest = text.split(start, 1)
    _, after = rest.split(end, 1)
    readme.write_text(before + start + headline() + end + after, encoding="utf-8")
    (ROOT / "docs" / "assets" / "demo.svg").write_text(demo_svg(), encoding="utf-8")
    print("updated README demo block and docs/assets/demo.svg")


if __name__ == "__main__":
    main()
