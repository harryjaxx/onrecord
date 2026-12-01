# Design note: how receipts decides a quote is real

## The problem

Language models extract insights from transcripts well. They also produce quotes that are *nearly* right: a word swapped, a clause added, two real sentences joined into one, a polite paraphrase in quotation marks. These are the hardest errors to spot, because they sound exactly like the customer. In production on a sales-call pipeline at a UK manufacturing company, the check caught 10 of 59 AI-extracted quotes (17%) as invented, and none of them looked wrong by eye.

## Why the check is deterministic

The obvious fix is to ask a second model whether each quote is supported. receipts deliberately does not do that:

- **A model judging a model inherits the same failure.** A checker that can be talked into "close enough" is not a check.
- **It must be repeatable.** The same inputs give the same verdict on every run, on every machine, so it can gate CI and the numbers in the README can be reproduced (`receipts demo`).
- **It needs no API key and sends nothing anywhere.** The user's own agent does the extracting; checking is plain code.

The trade-off is that receipts checks *wording*, not *meaning*. It answers "did the customer say these words, in this order?" and nothing more (see Limits).

## What counts as the same text

Before comparing, the quote and the source are both normalised:

1. Unicode NFKC, then casefold, so full-width forms, ligatures and case differences don't matter (`Straße` = `strasse`).
2. Every punctuation mark, symbol and run of whitespace becomes a single space, so commas, curly quotes and line breaks don't matter. Three kinds of symbol are kept, because swapping them changes the meaning: currency signs (`£50` ≠ `$50`), percent signs (`50%` ≠ `50`, though `50%` = `50 %`), and a plus or minus sign written against a number (`-5` ≠ `+5`). A hyphen between words is still ignored (`self-serve` = `self serve`).
3. A character and its combining accents are treated as one unit, so decomposed and precomposed accents compare equal.
4. Letters and digits of every script are kept. **Accents are kept by default** (`für` ≠ `fur`); `--fold-accents` relaxes this for transcription tools that drop them.

Normalisation keeps an index back to the original text, so verified quotes report exact character offsets (including any trailing accent marks) and timestamps in the source. When a transcript has its own cue times, those win over any timestamp the agent supplies.

## The honest liberties

Extractors legitimately shorten and clarify quotes. Two edits are allowed:

- **Elision.** `…`, `...` or a spaced em dash ` — ` between pieces. Each piece is checked separately.
- **Brackets.** `[like this]` marks a correction or clarification and is ignored. A quote that is *only* brackets is rejected, and so is any bracket longer than 5 words (`max_bracket_words`), so brackets cannot smuggle in a sentence the customer never said.

Everything else must match. A quote copied exactly as written, including any `...`, dashes or `[inaudible]` tags that are really in the source, is first tried as one contiguous piece; that is stricter than the split check, so it can only rescue genuine quotes.

## The rules

| Rule | Default | Why |
|---|---|---|
| Each piece must appear in the source | | The core check. |
| Pieces must appear **in the same order** | | Reordering changes meaning. |
| Each piece must start within **400 characters** of the previous piece's end | `--max-gap 400` | Stops quotes stitched together from opposite ends of a call. Measured on normalised text, so it behaves the same across file formats and scripts. |
| Matches sit on **whole-word boundaries** in spaced scripts | | "rice is way too expensive" must not match inside "price is way too expensive". |
| Each piece needs **4 words**, or **10 characters** in scripts written without spaces | `--min-words`, `--min-chars` | A two-word fragment matches almost anything, so it proves nothing. |
| Closest passage shown at similarity **≥ 0.6** | | Below that, a "closest" passage would mislead more than help. |

The search tries **every** occurrence of each piece, not just the first, so a phrase repeated earlier in a call never causes a false rejection. Failed search states are remembered, so very repetitive transcripts cannot make it slow.

A quote gets one of three statuses. When pieces disagree, the worst wins: `rejected`, then `too_short`, then `verified`.

- **verified**: every piece found, in order, within the gap.
- **rejected**: some piece is missing, out of order, or too far away. The report shows the closest real passage, found by sliding a window over the source and scoring it with `difflib`.
- **too_short**: nothing contradicts the quote, but at least one piece is too short to prove anything. It is never shown as verified and is listed separately.

Rejection rate = rejected ÷ (verified + rejected). `receipts check` exits 1 on any rejection (or above `--max-rejection-rate`), 0 otherwise; `--strict` also fails on too-short quotes; 2 means the input could not be read.

## Languages

The rules are script-aware rather than English-specific. Whether a piece is "spaced" is decided by its letters: if more than half come from Han, Hiragana, Katakana, Thai, Lao, Khmer or Myanmar, the character-count minimum applies and word boundaries are not required (those scripts have no spaces to anchor on). Korean is written with spaces and is treated as spaced. Matching and closest-passage search work on characters, so every script is handled the same way. The test suite includes a hand-labelled gold set in English, German and Japanese.

## Limits and threat model

receipts is a guard against **careless or overconfident extraction**, not against an adversary trying to fool it.

- It does not prove meaning. A quote that uses `…` to skip a "not" can pass if the remaining pieces are long enough and close together. Read quotes that use elisions with that in mind.
- The `insight` summary is the agent's own words and is not checked; only `quote` is.
- Brackets are trusted up to 5 words. A short bracketed "clarification" can still change the sense of a quote while being ignored by the check.
- It checks a quote against the source the extract names. A real quote attributed to the wrong customer is rejected (correctly), but a quote that exists in two sources can only confirm the one it names.

## Interfaces

- `receipts.match`: the checker core, standard library only.
- `receipts check` / `report` / `demo` / `schema`: the CLI.
- `receipts-mcp`: an MCP server (stdio, or streamable HTTP with `--http`) exposing `check_quotes`, `build_report` and `list_categories`. Inline input is capped at 2 MB per call; for larger batches run it locally and pass `sources_dir`. In `--http` mode the tools have no path parameters at all, so a remote caller can never make the server read its own disk.
- `skills/receipts/SKILL.md`: the extraction procedure for Claude Code, Codex and any agent that reads Agent Skills.
