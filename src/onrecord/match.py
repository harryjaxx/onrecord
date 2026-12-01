"""The checker core: does this quote really occur in its source?

Standard library only. Everything here is deterministic: no model judges another model.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterator
from dataclasses import dataclass, replace
from difflib import SequenceMatcher
from functools import lru_cache
from typing import Literal


@dataclass(frozen=True)
class MatchConfig:
    """Tunable rules. Defaults are the documented ones."""

    min_words: int = 4
    min_chars_unspaced: int = 10
    max_gap: int = 400
    fold_accents: bool = False
    near_miss_threshold: float = 0.6
    max_bracket_words: int = 5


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


_SIGNS = {"+": "+", "-": "-", "\u2212": "-", "\u2010": "-", "\u2011": "-", "\u2012": "-",
          "\u2013": "-"}


def _is_token_symbol(ch: str) -> bool:
    """Symbols that change meaning when swapped: £ vs $, 50% vs 50."""
    return unicodedata.category(ch) == "Sc" or ch in "%\u2030"


def _is_separator(ch: str) -> bool:
    cat = unicodedata.category(ch)
    return ch.isspace() or cat[0] in "PSZ" or cat == "Cc"


def _space(out: list[str], index: list[int], at: int) -> None:
    if out and out[-1] != " ":
        out.append(" ")
        index.append(at)


def _slow(text: str, i: int, stop: int, out: list[str], index: list[int], fold_accents: bool) -> None:
    """Full Unicode path, one base character plus its combining marks at a time."""
    n = len(text)
    while i < stop:
        # A base character plus its combining marks is one unit, so decomposed and
        # precomposed input normalise the same way.
        j = i + 1
        while j < n and unicodedata.category(text[j]).startswith("M"):
            j += 1
        next_is_digit = j < n and unicodedata.category(text[j]) == "Nd"
        for ch in _fold(text[i:j], fold_accents):
            if ch in _SIGNS and next_is_digit:
                _space(out, index, i)
                out.append(_SIGNS[ch])  # glued to its number: "-5" stays "-5"
                index.append(i)
            elif _is_token_symbol(ch):
                _space(out, index, i)
                out.extend([ch, " "])  # its own token: "50%" and "50 %" compare equal
                index.extend([i, i])
            elif _is_separator(ch):
                _space(out, index, i)
            elif unicodedata.category(ch) == "Cf":
                continue  # zero-width joiners, BOMs and the like carry no text
            else:
                out.append(ch)
                index.append(i)
        i = j


_ASCII_RUN = re.compile(r"[\x00-\x7f]+")
_ASCII_TOKEN = re.compile(r"[+-](?=[0-9])|[$%]|[A-Za-z0-9]+")


def _fast_ascii(text: str, start: int, stop: int, out: list[str], index: list[int]) -> None:
    """Same result as _slow for plain ASCII, done by the regex engine."""
    prev = start
    for m in _ASCII_TOKEN.finditer(text, start, stop):
        s, e = m.span()
        if s > prev:
            _space(out, index, prev)
        tok = m.group()
        if tok in ("+", "-"):
            _space(out, index, s)
            out.append(tok)
            index.append(s)
        elif tok in ("$", "%"):
            _space(out, index, s)
            out.extend([tok, " "])
            index.extend([s, s])
        else:
            out.extend(tok.lower())
            index.extend(range(s, e))
        prev = e
    if prev < stop:
        _space(out, index, prev)


def _finish(out: list[str], index: list[int]) -> Normalised:
    while out and out[-1] == " ":
        out.pop()
        index.pop()
    return Normalised("".join(out), tuple(index))


def _normalise_reference(text: str, fold_accents: bool = False) -> Normalised:
    """The plain per-character implementation; the tests hold the fast path to it."""
    out: list[str] = []
    index: list[int] = []
    _slow(text, 0, len(text), out, index, fold_accents)
    return _finish(out, index)


@lru_cache(maxsize=8)  # a batch checks many quotes against the same few sources
def normalise(text: str, *, fold_accents: bool = False) -> Normalised:
    """Casefold, unify compatibility forms, and turn punctuation, symbols and whitespace
    into single spaces, in any script. Returns the offset map back into ``text``."""
    out: list[str] = []
    index: list[int] = []
    pos, n = 0, len(text)
    for m in _ASCII_RUN.finditer(text):
        s, e = m.span()
        # Leave the run's last character to the Unicode path when what follows changes it:
        # a combining mark (e + U+0301) or a non-ASCII digit after a sign.
        if e < n:
            nxt = unicodedata.category(text[e])
            if nxt.startswith("M") or (text[e - 1] in "+-" and nxt == "Nd"):
                e -= 1
        # A sign right before a digit we just left to the Unicode path goes with it.
        if s < e < n and text[e - 1] in "+-" and unicodedata.category(text[e]) == "Nd":
            e -= 1
        if s > pos:
            _slow(text, pos, s, out, index, fold_accents)
            pos = s
        if e > pos:
            _fast_ascii(text, pos, e, out, index)
            pos = e
    if pos < n:
        _slow(text, pos, n, out, index, fold_accents)
    return _finish(out, index)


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


def _end(source: str, norm: Normalised, e: int) -> int:
    """Source offset just past normalised char e-1, including any trailing combining marks."""
    end = norm.index[e - 1] + 1
    while end < len(source) and unicodedata.category(source[end]).startswith("M"):
        end += 1
    return end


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

    failed: set[tuple[int, int]] = set()

    def search(k: int, prev_end: int) -> list[tuple[int, int]] | None:
        if k == len(needles):
            return []
        if (k, prev_end) in failed:
            return None
        needle, spaced = needles[k]
        for start in _occurrences(hay, needle, spaced, prev_end):
            if k > 0 and start - prev_end > max_gap:
                break  # occurrences ascend, so every later one is further away
            rest = search(k + 1, start + len(needle))
            if rest is not None:
                return [(start, start + len(needle))] + rest
        failed.add((k, prev_end))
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
    src = normalise(source, fold_accents=cfg.fold_accents)
    whole = normalise(quote, fold_accents=cfg.fold_accents).text
    if not span_too_short(quote, cfg):
        # Stricter than the split check: every word, brackets included, contiguous.
        start = next(_occurrences(src.text, whole, not is_unspaced(quote), 0), None)
        if start is not None:
            end = start + len(whole)
            return QuoteResult("verified", spans=((src.index[start], _end(source, src, end)),))
    spans = split_spans(quote)
    if not spans:
        return QuoteResult("rejected", reason="only bracketed text")
    for bracket in _BRACKETS.findall(quote):
        inner = normalise(bracket).text
        size = len(inner.replace(" ", "")) // 2 if is_unspaced(bracket) else len(inner.split())
        if size > cfg.max_bracket_words:
            return QuoteResult(
                "rejected", reason=f"bracketed text over {cfg.max_bracket_words} words: {bracket}"
            )
    short = [s for s in spans if span_too_short(s, cfg)]
    needles = [
        (normalise(s, fold_accents=cfg.fold_accents).text, not is_unspaced(s))
        for s in spans
        if not span_too_short(s, cfg)
    ]
    found: list[tuple[int, int]] = []
    if needles:
        match = _find_in_order(src.text, needles, cfg.max_gap)
        if match is None:
            return QuoteResult("rejected", reason=_why_rejected(src.text, needles, cfg))
        found = match
    if short:
        return QuoteResult("too_short", reason=f"span too short: {short[0]}")
    offsets = tuple((src.index[s], _end(source, src, e)) for s, e in found)
    return QuoteResult("verified", spans=offsets)


_MAX_NEAR_MISS_CHARS = 400
_SCAN_ALL_BELOW = 20_000


def _candidate_starts(q: str, hay: str, step: int, min_size: int) -> range | list[int]:
    """Window starts worth scoring. Small sources: every step. Large ones: only around the
    quote's three rarest words (or character trigrams in unspaced scripts)."""
    if len(hay) <= _SCAN_ALL_BELOW:
        return range(0, max(1, len(hay) - min_size + 1), step)
    if is_unspaced(q):
        tokens = [(q[i : i + 3], i) for i in range(0, max(1, len(q) - 2), 3)]
    else:
        tokens, pos = [], 0
        for word in q.split(" "):
            if len(word) >= 4:
                tokens.append((word, pos))
            pos += len(word) + 1
    counted = sorted(
        ((hay.count(tok), tok, offset) for tok, offset in tokens if tok and tok in hay),
        key=lambda t: t[0],
    )
    starts: set[int] = set()
    for _, tok, offset in counted[:3]:
        found = hay.find(tok)
        while found != -1 and len(starts) < 3000:
            starts.add(max(0, found - offset))
            found = hay.find(tok, found + 1)
    return sorted(starts)


def closest_passage(
    quote: str, source: str, cfg: MatchConfig = MatchConfig()
) -> tuple[str | None, float]:
    """The real passage that most resembles a rejected quote, as original source text,
    or None when nothing reaches ``cfg.near_miss_threshold``. Character-level, so it
    works for every script."""
    q = normalise(" ".join(split_spans(quote)) or quote, fold_accents=cfg.fold_accents).text
    q = q[:_MAX_NEAR_MISS_CHARS]
    src = normalise(source, fold_accents=cfg.fold_accents)
    hay = src.text
    if not q or not hay:
        return None, 0.0
    size_options = sorted({max(1, int(len(q) * 0.8)), len(q), int(len(q) * 1.2) or 1})
    step = max(1, len(q) // 4)

    def best_in(starts: range, best: tuple[float, int, int]) -> tuple[float, int, int]:
        for size in size_options:
            for start in starts:
                if start + size > len(hay) and start > 0:
                    continue
                ratio = SequenceMatcher(None, q, hay[start : start + size]).ratio()
                if ratio > best[0]:
                    best = (ratio, start, size)
        return best

    starts = _candidate_starts(q, hay, step, min(size_options))
    if not starts:
        return None, 0.0
    best = best_in(starts, (0.0, 0, len(q)))
    _, s0, _ = best
    best = best_in(range(max(0, s0 - step), min(len(hay), s0 + step + 1)), best)
    ratio, start, size = best
    if ratio < cfg.near_miss_threshold:
        return None, ratio
    end = min(len(hay), start + size)
    if not is_unspaced(quote):  # widen to whole words so the passage reads naturally
        while start > 0 and hay[start - 1] != " ":
            start -= 1
        while end < len(hay) and hay[end] != " ":
            end += 1
    return source[src.index[start] : _end(source, src, end)], ratio


def verify(quote: str, source: str, cfg: MatchConfig = MatchConfig()) -> QuoteResult:
    """check_quote, plus the closest real passage when the quote is rejected."""
    result = check_quote(quote, source, cfg)
    if result.status != "rejected":
        return result
    passage, ratio = closest_passage(quote, source, cfg)
    return replace(result, closest=passage, similarity=round(ratio, 3))
