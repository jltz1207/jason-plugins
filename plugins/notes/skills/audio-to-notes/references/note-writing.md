# Transcript → Note

Turn a spoken-word transcript into a note someone can learn from **without listening to
the recording** — and, when they do want to re-listen, can jump straight to the right
place. Input: `.audio-to-notes/transcripts/{stem}.md`, one `[MM:SS] text` line per
segment. Output: `<cwd>/{stem}.md`.

There are no pictures to lean on. Everything the speaker drew, pointed at or read off a
slide exists only as words in the transcript — so structure (tables, mermaid) has to do
the work images would otherwise do.

## The three stages

Do them in order. They exist because a note written straight from a transcript reads
like a transcript.

### 1. Gap Analysis

Read the **whole** transcript first. Note:

- which concepts it covers, and how they depend on each other
- where a table or a diagram would beat prose
- where the speaker is vague, or leans on a previous lesson (say so — do not invent)
- where the speaker clearly refers to something visual the listener cannot see (「你看這個
  圖」「螢幕上這條線」) — reconstruct what you can from the words, and say plainly what
  is missing rather than pretending
- which proper nouns the ASR clearly mangled
- **the `[MM:SS]` at which each topic starts** — you need these for the headings

### 2. Design Spec

Decide: the title, the `##` sections, the start time of each (from stage 1), and where
tables and mermaid diagrams go.

### 3. Note Generation

Write the markdown per the format below.

## Format

```markdown
---
source_audio: <original audio filename>
duration: <MM:SS or H:MM:SS, from the inventory>
created: <YYYY-MM-DD, today>
tags: [<judge from content>]
status: draft
---

# <title>

## <section> (MM:SS)

<prose, tables, mermaid>
```

## Heading timestamps

Every `##` heading ends with the start time of that section in parenthesis:
`## 風險管理 (12:34)`, or `## 總結 (1:02:17)` past one hour.

- **Take it from a real transcript line** — copy, verbatim, the `[MM:SS]` (or `[H:MM:SS]`
  past one hour — the transcript already uses the heading form) of the line where the
  section's topic actually begins. Never estimate, interpolate or round. A timestamp that seeks to
  the wrong place is worse than none.
- Headings are in time order. If you regroup content so a section draws from two separate
  stretches of the recording, use the time of the first stretch.
- `###` sub-headings do not need a time. Add one only if it is a genuinely separate
  stretch someone would want to jump to.
- **Nowhere else.** No timestamps in body text, no 「錄音 03:41 處講到」, no `^t-MM-SS`
  block anchors. Times that are part of the content ("2007–2008 年", 「打底過程用了超過
  一年」) are of course fine.

## Output rules

**Language.** Body text in **繁體中文** even though the transcript comes out simplified
— convert it. Keep technical terms in English (`VCP`, `pivot`, `RS Rating`, tickers);
gloss an uncommon one on first use: 「VCP（Volatility Contraction Pattern，波動收縮形態）」.

**No self-test section.** Do not append quizzes, review or practice questions.
Exception: if the speaker sets homework — 「回去看 Amazon 的 25 年圖」 — record it as
「講者給的練習」. That is content, not your invention.

**Fix what the speaker corrected.** If they misspeak then correct themselves, keep only
the corrected version.

**Concise, but every detail survives.** The goal is 去蕪存菁, not summarising. Cut
filler, repetition and false starts; keep **every number, threshold, step, exception,
causal link and judgement criterion**. The test: *could a reader who never heard the
recording reconstruct every actual decision rule the speaker gave?* Never generalise a
specific away — 「市值要 3 億美元以上」 must not become 「市值要夠大」.

**Prefer diagrams and tables over prose.** Whenever the content is a process, a
filtering/narrowing funnel, a classification, a comparison, or a cause-effect chain,
reach for `mermaid` or a markdown table first. Funnels with real numbers are especially
worth a `flowchart`. Wrap CJK node labels in double quotes — `A["第一階段<br>做底"]` — or
mermaid fails to parse. With no images in the note, this matters more than it does for
video notes.

## Uncertain terms: `[VERIFY]`

ASR mangles names, book titles, tickers and jargon constantly, and with no slides there is
no picture to settle it. So:

1. **Use context first.** A garbled word next to a clear one often resolves itself — "Marcus
   Smith" in a sentence about stock screeners is **MarketSmith**; "IOS Ranking" beside
   "relative strength" is **RS Ranking**.
2. **Then WebSearch, when available,** for names, book titles, companies and tickers that
   context alone cannot pin down. A confirmed term is written correctly with no marker.
3. **Otherwise mark `[VERIFY]`** with the suspected term and why: 「StockTrust [VERIFY]
   — 可能是 StockCharts」.

Never silently "correct" a term into something plausible you have not confirmed — an
unmarked wrong name is worse than a marked uncertain one.

## Finishing each note

1. Write `<cwd>/{stem}.md`
2. Run `check_note.py` — fix every FAIL before going on
3. Update the row in `.audio-to-notes/progress.md`
4. Report: the section structure with times, every `[VERIFY]`, and which terms WebSearch
   confirmed
5. On a batch: stop and wait before starting the next one.
