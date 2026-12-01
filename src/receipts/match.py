"""The checker core: does this quote really occur in its source?

Standard library only. Everything here is deterministic: no model judges another model.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass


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
