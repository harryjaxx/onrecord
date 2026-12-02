---
name: onrecord
description: Voice-of-customer analysis with verified quotes. Use when asked to analyse sales calls, demo calls, customer interviews, reviews or support transcripts for objections, pain points, buying reasons, competitor mentions or feature requests. Extracts insights with verbatim quotes, then checks every quote word for word against its source with the onrecord tool, so no invented quote reaches the report.
---

# onrecord: customer insights with verified quotes

You extract insights. The `onrecord` tool checks your quotes. **A quote it rejects never goes in front of the user.**

## 0. Make sure the tool is available

Run `onrecord --version`. If it is missing, run `pip install onrecord`. If you have no shell but have the `onrecord` MCP tools (`list_sources`, `check_quotes`, `build_report`, `list_categories`), use those instead of the commands below.

## 1. List the sources

Find the folder of sources the user means: `.txt`, `.md`, `.vtt`, `.srt` or a `.csv` of reviews (one row per review, columns `id` and `text`). Each file's name without its extension is its source ID; for a CSV, each row's `id` is.

## 2. Load the categories

Run `onrecord schema` to see the extract format. The default categories are `objection`, `pain_point`, `buying_reason`, `competitor_mention` and `feature_request` (or call `list_categories`). Use only these keys unless the user gives a categories file.

## 3. Write one extract per source

Write `extracts/<source_id>.json`:

```json
{"source_id": "call-07", "insights": [
  {"category": "objection", "insight": "Price is double the current tool",
   "quote": "we were quoted almost double by the other lot", "theme": "price"}
]}
```

Rules for `quote`, which the check enforces:
- Copy it **character for character** from the source. Never paraphrase, tidy or translate inside `quote`; put your own words in `insight`.
- To skip words, use `…` between pieces that appear **in the same order** and close together in the source.
- Use `[square brackets]` only for a short correction or clarification. Bracketed text is ignored by the check.
- Quote at least 4 words (10 characters in Chinese, Japanese or Thai). Shorter quotes are reported as too short to check.
- Add a short lowercase `theme` (for example `price`, `migration`, `integrations`) and reuse the same theme across sources, so the report can rank what comes up most.

## 4. Check every quote

```bash
onrecord check <sources> extracts --out results.json
```

## 5. Fix rejections honestly

For each rejected quote, look at `closest` in `results.json`. Either replace the quote with the real passage, copied verbatim, or delete the insight. **Never reword a quote to make it pass.** Run `onrecord check` again until it exits 0.

## 6. Report

```bash
onrecord report <sources> extracts --out report.md
```

Show the user the two headline lines and the top themes per category. Present only verified quotes. If any quotes were rejected, say how many and that they were left out.
