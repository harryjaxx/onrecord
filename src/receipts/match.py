"""The checker core: does this quote really occur in its source?

Standard library only. Everything here is deterministic: no model judges another model.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class MatchConfig:
    """Tunable rules. Defaults are the documented ones."""

    min_words: int = 4
    min_chars_unspaced: int = 10
    max_gap: int = 400
    fold_accents: bool = False
    near_miss_threshold: float = 0.6


@dataclass(frozen=True)
class Normalised:
    """Normalised text plus, for each of its characters, the offset in the input it came from."""

    text: str
    index: tuple[int, ...]


def _fold(piece: str, fold_accents: bool) -> str:
    piece = unicodedata.normalize("NFKC", unicodedata.normalize("NFKC", piece).casefold())
    if fold_accents:
        piece = "".join(
            c for c in unicodedata.normalize("NFD", piece) if unicodedata.category(c) != "Mn"
        )
        piece = unicodedata.normalize("NFC", piece)
    return piece


def _is_separator(ch: str) -> bool:
    cat = unicodedata.category(ch)
    return ch.isspace() or cat[0] in "PSZ" or cat == "Cc"


def normalise(text: str, *, fold_accents: bool = False) -> Normalised:
    """Casefold, unify compatibility forms, and turn punctuation, symbols and whitespace
    into single spaces, in any script. Returns the offset map back into ``text``."""
    out: list[str] = []
    index: list[int] = []
    i, n = 0, len(text)
    while i < n:
        # A base character plus its combining marks is one unit, so decomposed and
        # precomposed input normalise the same way.
        j = i + 1
        while j < n and unicodedata.category(text[j]).startswith("M"):
            j += 1
        for ch in _fold(text[i:j], fold_accents):
            if _is_separator(ch):
                if out and out[-1] != " ":
                    out.append(" ")
                    index.append(i)
            elif unicodedata.category(ch) == "Cf":
                continue  # zero-width joiners, BOMs and the like carry no text
            else:
                out.append(ch)
                index.append(i)
        i = j
    while out and out[-1] == " ":
        out.pop()
        index.pop()
    return Normalised("".join(out), tuple(index))


_BRACKETS = re.compile(r"\[[^\]]*\]")
_ELISION = re.compile(r"\.{2,}|…| — ")
_UNSPACED_PREFIXES = (
    "CJK UNIFIED IDEOGRAPH",
    "CJK COMPATIBILITY IDEOGRAPH",
    "HIRAGANA",
    "KATAKANA",
    "HALFWIDTH KATAKANA",
    "THAI",
    "LAO",
    "KHMER",
    "MYANMAR",
)


def split_spans(quote: str) -> list[str]:
    """Drop [bracketed] corrections and split on elisions (..., …, spaced em dash)."""
    without_brackets = _BRACKETS.sub("", quote)
    return [s.strip() for s in _ELISION.split(without_brackets) if s.strip()]


def is_unspaced(span: str) -> bool:
    """True when most of the span's letters come from scripts written without spaces."""
    letters = [c for c in span if unicodedata.category(c).startswith("L")]
    if not letters:
        return False
    unspaced = sum(1 for c in letters if unicodedata.name(c, "").startswith(_UNSPACED_PREFIXES))
    return unspaced * 2 > len(letters)


def span_too_short(span: str, cfg: MatchConfig) -> bool:
    """Too short to prove anything: fewer than min_words words, or fewer than
    min_chars_unspaced characters for scripts written without spaces."""
    text = normalise(span).text
    if is_unspaced(span):
        return len(text.replace(" ", "")) < cfg.min_chars_unspaced
    return len(text.split()) < cfg.min_words


Status = Literal["verified", "rejected", "too_short"]


@dataclass(frozen=True)
class QuoteResult:
    """Outcome for one quote. ``spans`` are (start, end) offsets into the source text."""

    status: Status
    spans: tuple[tuple[int, int], ...] = ()
    reason: str | None = None
    closest: str | None = None
    similarity: float | None = None


def _occurrences(hay: str, needle: str, spaced: bool, begin: int) -> Iterator[int]:
    """Every start of ``needle`` in ``hay`` at or after ``begin``. For spaced scripts the
    match must sit on word boundaries, so "rice" never matches inside "price"."""
    start = hay.find(needle, begin)
    while start != -1:
        end = start + len(needle)
        if not spaced or (
            (start == 0 or hay[start - 1] == " ") and (end == len(hay) or hay[end] == " ")
        ):
            yield start
        start = hay.find(needle, start + 1)


def _find_in_order(
    hay: str, needles: list[tuple[str, bool]], max_gap: float
) -> list[tuple[int, int]] | None:
    """Depth-first search over all occurrences: one per needle, in order, each starting
    within ``max_gap`` characters of the previous one's end."""

    def search(k: int, prev_end: int) -> list[tuple[int, int]] | None:
        if k == len(needles):
            return []
        needle, spaced = needles[k]
        for start in _occurrences(hay, needle, spaced, prev_end):
            if k > 0 and start - prev_end > max_gap:
                break  # occurrences ascend, so every later one is further away
            rest = search(k + 1, start + len(needle))
            if rest is not None:
                return [(start, start + len(needle))] + rest
        return None

    return search(0, 0)


def _why_rejected(hay: str, needles: list[tuple[str, bool]], cfg: MatchConfig) -> str:
    if any(next(_occurrences(hay, n, s, 0), None) is None for n, s in needles):
        return "not found in source"
    if _find_in_order(hay, needles, float("inf")) is not None:
        return f"gap over {cfg.max_gap} characters"
    return "spans out of order"


def check_quote(quote: str, source: str, cfg: MatchConfig = MatchConfig()) -> QuoteResult:
    """Verify one quote against its own source. Deterministic; no closest-passage search."""
    if not normalise(quote).text:
        return QuoteResult("too_short", reason="empty quote")
    spans = split_spans(quote)
    if not spans:
        return QuoteResult("rejected", reason="only bracketed text")
    short = [s for s in spans if span_too_short(s, cfg)]
    needles = [
        (normalise(s, fold_accents=cfg.fold_accents).text, not is_unspaced(s))
        for s in spans
        if not span_too_short(s, cfg)
    ]
    src = normalise(source, fold_accents=cfg.fold_accents)
    found: list[tuple[int, int]] = []
    if needles:
        match = _find_in_order(src.text, needles, cfg.max_gap)
        if match is None:
            return QuoteResult("rejected", reason=_why_rejected(src.text, needles, cfg))
        found = match
    if short:
        return QuoteResult("too_short", reason=f"span too short: {short[0]}")
    offsets = tuple((src.index[s], src.index[e - 1] + 1) for s, e in found)
    return QuoteResult("verified", spans=offsets)
