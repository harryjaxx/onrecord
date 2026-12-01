"""Read transcripts, subtitles and review exports into plain text sources."""

from __future__ import annotations

import csv
import io
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

SUFFIXES = {".txt", ".md", ".vtt", ".srt", ".csv"}
_TIMING = re.compile(r"^\s*((?:\d+:)?\d{1,2}:\d{2})[.,]\d+\s*-->")
_TAG = re.compile(r"<[^>]+>")


class SourceError(ValueError):
    """A source could not be read."""


@dataclass(frozen=True)
class Source:
    id: str
    text: str
    path: str
    cues: tuple[tuple[int, str], ...] = ()


def _decode(path: Path) -> str:
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise SourceError(f"cannot read {path}: {exc.strerror}") from exc
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise SourceError(f"cannot decode {path}: not UTF-8 or Windows-1252")


def _hms(stamp: str) -> str:
    parts = stamp.split(":")
    while len(parts) < 3:
        parts.insert(0, "00")
    return ":".join(p.zfill(2) for p in parts)


def _subtitles(path: Path, raw: str) -> Source:
    pieces: list[str] = []
    cues: list[tuple[int, str]] = []
    offset = 0
    for block in re.split(r"\n\s*\n", raw.replace("\r\n", "\n").replace("\r", "\n").strip()):
        lines = block.split("\n")
        timing = next((i for i, line in enumerate(lines) if _TIMING.match(line)), None)
        if timing is None:
            continue  # WEBVTT header, NOTE, STYLE or REGION blocks
        text = " ".join(
            unicodedata.normalize("NFC", _TAG.sub("", line)).strip() for line in lines[timing + 1 :]
        ).strip()
        if not text:
            continue
        if pieces:
            offset += 1  # the joining space
        cues.append((offset, _hms(_TIMING.match(lines[timing]).group(1))))
        pieces.append(text)
        offset += len(text)
    return Source(path.stem, " ".join(pieces), str(path), tuple(cues))


def _csv_rows(path: Path, raw: str, id_col: str, text_col: str) -> list[Source]:
    reader = csv.DictReader(io.StringIO(raw))
    if not reader.fieldnames or text_col not in reader.fieldnames:
        raise SourceError(f"{path}: no '{text_col}' column (found {reader.fieldnames})")
    rows = []
    for n, row in enumerate(reader, start=1):
        source_id = (row.get(id_col) or "").strip() or f"row-{n}"
        text = unicodedata.normalize("NFC", row[text_col] or "")
        rows.append(Source(source_id, text, f"{path}#{n}"))
    return rows


def load_sources(
    path: Path, *, csv_id_col: str = "id", csv_text_col: str = "text"
) -> dict[str, Source]:
    """Load one file or every supported file in a directory, keyed by source ID."""
    path = Path(path)
    if path.is_dir():
        files = sorted(p for p in path.iterdir() if p.suffix.lower() in SUFFIXES)
    elif path.suffix.lower() in SUFFIXES:
        files = [path]
    elif path.exists():
        raise SourceError(f"{path}: unsupported file type (use {', '.join(sorted(SUFFIXES))})")
    else:
        files = [path]
    sources: dict[str, Source] = {}
    for file in files:
        raw = _decode(file)
        suffix = file.suffix.lower()
        if suffix == ".csv":
            loaded = _csv_rows(file, raw, csv_id_col, csv_text_col)
        elif suffix in {".vtt", ".srt"}:
            loaded = [_subtitles(file, raw)]
        else:
            loaded = [Source(file.stem, unicodedata.normalize("NFC", raw), str(file))]
        for src in loaded:
            if src.id in sources:
                raise SourceError(f"duplicate source id '{src.id}' ({sources[src.id].path}, {src.path})")
            sources[src.id] = src
    return sources


def timestamp_at(src: Source, offset: int) -> str | None:
    """Start time of the cue containing ``offset``, or None for sources without timings."""
    stamp = None
    for cue_offset, cue_stamp in src.cues:
        if cue_offset > offset:
            break
        stamp = cue_stamp
    return stamp
