from onrecord.check import RunSummary, check_extracts, exit_code
from onrecord.schema import Insight
from onrecord.sources import Source

SOURCES = {"call-1": Source("call-1", "we were quoted almost double by the other lot", "x")}


def _ins(source_id, quote):
    return Insight(source_id=source_id, category="objection", insight="i", quote=quote)


def test_unknown_source_rejected_not_raised():
    checked, summary = check_extracts(
        SOURCES, [_ins("call-1", "we were quoted almost double"), _ins("call-99", "anything at all here")]
    )
    assert checked[0].result.status == "verified"
    assert checked[1].result.status == "rejected"
    assert checked[1].result.reason == "unknown source: call-99"
    assert summary.sources == 1
    assert summary.quotes == 2


def test_summary_arithmetic():
    s = RunSummary.from_counts(sources=3, verified=8, rejected=2, too_short=1)
    assert s.quotes == 11
    assert s.rejection_rate == 0.2


def test_rate_zero_when_nothing_checked():
    assert RunSummary.from_counts(sources=0, verified=0, rejected=0, too_short=2).rejection_rate == 0.0


def test_exit_codes():
    clean = RunSummary.from_counts(sources=1, verified=5, rejected=0, too_short=0)
    bad = RunSummary.from_counts(sources=1, verified=8, rejected=2, too_short=0)
    short = RunSummary.from_counts(sources=1, verified=5, rejected=0, too_short=1)
    assert exit_code(clean) == 0
    assert exit_code(bad) == 1
    assert exit_code(bad, max_rejection_rate=0.25) == 0
    assert exit_code(short) == 0
    assert exit_code(short, strict=True) == 1
