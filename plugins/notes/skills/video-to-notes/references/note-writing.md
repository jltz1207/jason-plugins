# Transcript + Keyframes → Note

Turn a spoken-word transcript into a note someone can learn from **without watching
the video**. Input, from the pipeline stages:

- `.video-to-notes/transcripts/{stem}.md` — one `[MM:SS] text` line per segment
- `.video-to-notes/slides/{stem}/NNNN_tMM-SS.png` — keyframes, `tMM-SS` being the timestamp

Output: `<cwd>/{stem}.md`.

## The four stages

Do them in order. They exist because a note written straight from a transcript reads
like a transcript.

### 1. Gap Analysis

Read the **whole** transcript first. Note:

- which concepts it covers, and how they depend on each other
- where a table or a diagram would beat prose
- where the speaker is vague, or leans on a previous lesson (say so — do not invent)
- which proper nouns the ASR clearly mangled
- rough time spans for each topic — you need these to place images in stage 2

### 2. Slide Review

**Look at the images — actually open them with the Read tool.** Do not guess from
filenames.

> **Read them efficiently.** A 50–60 frame folder typically holds only **10–15 distinct
> visuals**; the rest are the same slide re-sampled with a different burned-in subtitle.
> Consecutive frames are usually identical. So **sample across the sections you found in
> stage 1** rather than reading 0001→0060 in order — open one frame per topic, and only
> look at neighbours when the picture actually changed. That is the difference between a
> dozen image reads and sixty.

Map each frame to the passage nearest its `tMM-SS`. Note which frames are worth
embedding, which are duplicates, and **which ones settle an ASR question**.

### 3. Design Spec

Decide: the title, the `##` sections and which transcript span each covers (**internal
planning — the spans never appear in the note**), where each image goes, and where
tables and mermaid diagrams go.

### 4. Note Generation

Write the markdown per the format below.

## Format

```markdown
---
source_video: <original MP4 filename>
duration: <MM:SS, from the inventory>
created: <YYYY-MM-DD, today>
tags: [<judge from content>]
status: draft
---

# <title>

## <section>

<prose, tables, mermaid, and images each followed by their blockquote>
```

## Output rules

**Language.** Body text in **繁體中文** even though the transcript comes out simplified
— convert it. Keep technical terms in English (`VCP`, `pivot`, `RS Rating`, tickers);
gloss an uncommon one on first use: 「VCP（Volatility Contraction Pattern，波動收縮形態）」.

**No timing in the note.** No `^t-MM-SS` block anchors on headings. No "影片 03:41 處講到".
The transcript's `[MM:SS]` and the filename's `tMM-SS` are *your* working tools for
locating things — they must not leak into the output. Frontmatter `duration` is fine;
so are times that are part of the content ("2007–2008 年", "打底過程用了超過一年").

**No self-test section.** Do not append quizzes, review or practice questions.
Exception: if the speaker sets homework — 「回去看 Amazon 的 25 年圖」 — record it as
「講者給的練習」. That is content, not your invention.

**Fix what the speaker corrected.** If they misspeak then correct themselves, keep only
the corrected version.

**Concise, but every detail survives.** The goal is 去蕪存菁, not summarising. Cut
filler, repetition and false starts; keep **every number, threshold, step, exception,
causal link and judgement criterion**. The test: *could a reader who never saw the video
reconstruct every actual decision rule the speaker gave?* Never generalise a specific
away — 「市值要 3 億美元以上」 must not become 「市值要夠大」.

**Prefer diagrams and tables over prose.** Whenever the content is a process, a
filtering/narrowing funnel, a classification, a comparison, or a cause-effect chain,
reach for `mermaid` or a markdown table first. Funnels with real numbers are especially
worth a `flowchart`. Wrap CJK node labels in double quotes — `A["第一階段<br>做底"]` — or
mermaid fails to parse.

## Images

Embed as `![[slides/{stem}/FILENAME.png]]` while drafting; `embed_images.py` converts
them at the end.

- **Pick only what genuinely helps**: concrete data, charts, screen setups, step-by-step
  UI, comparisons, book covers, diagrams. Skip transitions, talking heads, decoration.
- **Never embed the same picture twice.** Where many frames share a base image, take the
  one with the most information — the annotated one, the one with the title text.
- **Every image gets a `>` blockquote underneath** explaining what it shows: what the
  colours, labels and numbers mean, and how it connects to the surrounding text. Target:
  the reader understands the picture without the video. **This blockquote is where most
  of the note's value gets added** — the picture alone is not an explanation.
- A section may carry several images, but each must correspond to what was actually on
  screen at that point, each needs its own explanation, and none may be a duplicate.

### When a section has no usable frame

Keyframes were sampled by a machine on a fixed interval; it did not know what was being
said. If a passage clearly points at the screen (「你看這裡」「這個位置」「這條線」
「呢個就係」) and nothing nearby covers it, **grab that frame instead of silently
skipping** — see SKILL.md Step 6 for the `extract_frame_at.py` call. Better to pull a
frame and not use it than to leave a section that needed a picture without one. Silent
gaps are the failure mode here: earlier notes lost their first five sections' images
this way and nothing in the file showed anything was missing.

### Inlining the images (required)

`![[...]]` wikilinks only resolve inside a vault. A note written to cwd references
`slides/` outside any vault, so it renders with broken images everywhere else. After the
prose is final:

```bash
python "<skill>/scripts/embed_images.py" "<cwd>/{stem}.md" --work-dir .video-to-notes
```

It rewrites each wikilink into a **markdown reference link**, collecting every base64
payload at the **end of the file** (`[label]: data:image/jpeg;base64,...`) and leaving a
one-line `![name][label]` in the body. Inline payloads would put 200 KB blobs in the
middle of the prose and make the note unreadable and uneditable. Images are downscaled
to 1280px JPEG q80 first (`--width` / `--quality` to adjust — raise `--width` if chart
labels come out too soft). It is idempotent and also relocates older inline payloads, so
it is safe to re-run after editing.

Verify the reported image count matches what you embedded. A finished note runs ~1–2 MB;
far beyond that means too many images — go back and cut. Keep the raw PNGs; they are
needed to re-encode later.

## Uncertain terms: `[VERIFY]`

ASR mangles names, book titles, tickers and jargon constantly. Mark anything you are
unsure of with `[VERIFY]` plus a short note on what you suspect and why.

**But check the slides first.** The picture usually settles it, and a confirmed term
should be written correctly with no marker at all. Real examples: the audio's "Marcus
Smith" was **MarketSmith**; "StockTrust" was **StockCharts**; "IOS Ranking" was
**RS Ranking**; the ticker "CCC" was confirmed as **Clarivate Analytics**; "match.com"
as **MTCH Match Group**. Slides also confirmed dozens of figures the transcript garbled.
Reserve `[VERIFY]` for what genuinely stays unresolved after looking.

## Finishing each note

1. Write `<cwd>/{stem}.md`
2. Run `embed_images.py` — confirm the image count
3. Run `check_note.py` — fix every FAIL before going on
4. Update the row in `.video-to-notes/progress.md`
5. Report: the section structure, **which images you embedded and why those ones**, and
   every `[VERIFY]`. **Do not paste the whole note** — it contains base64 and will flood
   the terminal. Paste a specific section only if asked.
6. On a batch: stop and wait before starting the next one.
