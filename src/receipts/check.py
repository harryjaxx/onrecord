"""Check a batch of extracts against their sources."""

from __future__ import annotations

from dataclasses import dataclass

from .match import MatchConfig, QuoteResult, verify
from .schema import Insight
from .sources import Source


@dataclass(frozen=True)
class CheckedInsight:
    insight: Insight
    result: QuoteResult


@dataclass(frozen=True)
class RunSummary:
    sources: int
    quotes: int
    verified: int
    rejected: int
    too_short: int
    rejection_rate: float

    @classmethod
    def from_counts(cls, *, sources: int, verified: int, rejected: int, too_short: int) -> RunSummary:
        checked = verified + rejected
        rate = rejected / checked if checked else 0.0
        return cls(sources, verified + rejected + too_short, verified, rejected, too_short, rate)


def check_extracts(
    sources: dict[str, Source], insights: list[Insight], cfg: MatchConfig = MatchConfig()
) -> tuple[list[CheckedInsight], RunSummary]:
    """Verify every insight's quote against its own source. Never raises on bad IDs."""
    checked = []
    for insight in insights:
        source = sources.get(insight.source_id)
        if source is None:
            result = QuoteResult("rejected", reason=f"unknown source: {insight.source_id}")
        else:
            result = verify(insight.quote, source.text, cfg)
        checked.append(CheckedInsight(insight, result))
    counts = {s: sum(1 for c in checked if c.result.status == s) for s in ("verified", "rejected", "too_short")}
    return checked, RunSummary.from_counts(sources=len(sources), **counts)


def exit_code(
    summary: RunSummary, *, strict: bool = False, max_rejection_rate: float | None = None
) -> int:
    """0 when the run passes the gate, 1 when it fails."""
    if strict and summary.too_short:
        return 1
    if summary.rejected == 0:
        return 0
    if max_rejection_rate is not None and summary.rejection_rate <= max_rejection_rate:
        return 0
    return 1
