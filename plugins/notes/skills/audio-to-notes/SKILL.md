---
name: audio-to-notes
description: Turn an audio recording (or a folder of them) into a structured Obsidian note, end to end — normalise the audio, transcribe with timestamps via faster-whisper, then write a study note whose section headings carry the start time for re-listening. Built for single-speaker course / lecture recordings (mp3, m4a, wav, flac, ogg, opus…). Use when the user runs /audio-to-notes, or says "把錄音轉成筆記", "把這個 mp3 寫成 note", "音檔轉逐字稿再寫筆記", "transcribe this recording and write notes". Also usable for a transcript-only run via --stage transcript.
argument-hint: <audio-or-folder> [-o OUT_DIR] [--lang yue|zh|en] [--stage audio|transcript|note]
---

# Audio → Note

One skill for the whole pipeline:

```
lecture.mp3 → audio.wav (16 kHz mono) → transcript (+timestamps) → note.md
```

Everything the pipeline needs is bundled in this skill's `scripts/`. Every script is
**idempotent** (re-running skips work already done), so an interrupted run resumes by
simply being run again.

**Two reference files carry the detail. Load them when you reach that stage:**

| File | Load it before |
|---|---|
| [references/pipeline.md](references/pipeline.md) | running any script — flags, speed numbers, and the gotchas already fixed |
| [references/note-writing.md](references/note-writing.md) | writing any note — the three stages and every output rule |

Loading `note-writing.md` is **not optional** before Step 6. The note rules are specific
— in particular the heading-timestamp rule — and a plausible-looking note that ignores
them is wasted work.

## The one thing to get right up front

Transcription is the bottleneck by an order of magnitude: on CPU, `large-v3` takes
roughly **1.3× the recording's length** (slower than real time), and the first run also
downloads ~3 GB of model weights. A 60-minute lecture is ~80 minutes of transcription. So:

- **Quote the user an ETA before starting** — get durations via `ffprobe` first (Step 2).
- **Run the transcription with `run_in_background`.** Never block on it.
- On a folder, do **one recording end to end** and stop for confirmation before the rest.

## Output layout

The note lands **in the current working directory**; everything else goes in a hidden
`.audio-to-notes/` folder beside it:

```
<cwd>/
  lecture.md                  <- the finished note
  .audio-to-notes/
    audio/lecture.wav
    transcripts/lecture.md|.srt
    logs/transcribe.log
    inventory.md
    progress.md
```

### Flags

| Flag | Effect |
|---|---|
| `-o OUT_DIR` | Put the note in `OUT_DIR` instead of cwd; `.audio-to-notes/` moves with it |
| `--lang yue\|zh\|en` | Spoken language for Whisper |
| `--stage audio\|transcript\|note` | Stop after the named stage. `--stage transcript` is the transcript-only run; `--stage note` reuses an existing transcript |
| `--vault DIR` | **Only on an explicit request.** Copy the finished note into `DIR` (an Obsidian vault). Never assume it. |

`--stage` is executed by simply not running the later steps — the scripts are
independent, so skipping is free and re-running is safe.

> **Collision policy.** If `<cwd>/lecture.md` already exists, **never overwrite it** — a
> note is the one artifact here that may have been edited by hand. On a single recording,
> stop and ask the user. In a batch, skip that recording, mark it in `progress.md`, and
> list it in the next report. The intermediate stages are safe to re-run: they skip
> existing files.

## Step 1 — Settle the inputs

The invocation argument (`$ARGUMENTS`) is the recording or folder. `C://123.mp3` and
`"C:\path with spaces\123.m4a"` both occur — normalise doubled slashes, strip quotes, and
verify the path resolves before going further. Video files are accepted too (the audio
track is used), but for lecture videos with slides `/video-to-notes` is the better tool —
say so.

Ask only for what you cannot infer:

| Setting | How to settle it |
|---|---|
| **Spoken language** | Whisper code: `yue` Cantonese, `zh` Mandarin, `en` English. **Cantonese is routinely mis-set to `zh`** — if the filenames are Traditional Chinese, or the source is Hong Kong, use `yue`. When genuinely unsure, ask; a wrong language wrecks the whole transcript. |
| **Note output language** | Default: **繁體中文** body, technical terms kept in English. Not the same thing as the spoken language — see `note-writing.md`. |
| **Multiple recordings** | A folder, or several paths. Confirm the scope, then follow the pacing rule below. |

## Step 2 — Environment + inventory

Check, and report what is missing with the exact install command — **never install large
packages yourself**:

```bash
ffmpeg -version          # ffmpeg + ffprobe
python --version         # 3.9+
nvidia-smi               # absent = CPU only, so the ~1.3x-duration figure applies
pip show faster-whisper  # transcription
```

Then build an inventory (`ffprobe` duration + size, sorted by name), write it to
`.audio-to-notes/inventory.md`, and **use it to quote the ETA**. The inventory duration
is also what goes into the note's frontmatter.

> **Windows PATH trap.** After `winget install Gyan.FFmpeg`, a shell that was already
> running keeps the old PATH, so `ffmpeg` looks missing when it installed fine. Check
> `%LOCALAPPDATA%\Microsoft\WinGet\Links\ffmpeg.exe` directly before concluding anything
> is wrong, and use that directory for the rest of the session.

## Step 3 — Normalise the audio (seconds per file)

```bash
python "<skill>/scripts/extract_audio.py" "<audio-or-folder>" -o .audio-to-notes/audio
```

Re-encodes everything — including input WAVs — to 16 kHz mono `pcm_s16le`, which is what
Whisper wants, and pads corrupt-packet gaps so timestamps stay true to the source.

## Step 4 — Transcribe (SLOW — background it)

```bash
python "<skill>/scripts/transcribe.py" <INPUT> -o .audio-to-notes/transcripts \
  --language yue --device cpu --compute-type int8 --log-file .audio-to-notes/logs/transcribe.log
```

`<INPUT>` is **one WAV** (`.audio-to-notes/audio/lecture.wav`) for a single recording and
for the **first recording of a batch** — see Pacing. Pass the whole `.audio-to-notes/audio`
folder only after the user has approved the format; already-transcribed files are skipped.

Writes `transcripts/{stem}.md` (one `[MM:SS] text` line per segment, `[H:MM:SS]` from one
hour on) plus `.srt`. Loads the model once and loops over every file, printing a
`[progress]` line about once a minute. **Exit code 1 means at least one file failed** —
check the log before going on.

**Run this with `run_in_background`** and tell the user the ETA. With CUDA use
`--device cuda --compute-type float16`. Locking the screen does not pause it;
**sleep/hibernate does** — worth saying for overnight runs.

If the scope is transcript-only, stop here and report.

## Step 5 — Sanity-check the transcript

Before writing anything, show the user the **first ~30 lines** of the transcript on the
first recording of a run. A wrong `--lang`, a music intro that Whisper hallucinated over,
or a near-silent file all show up here, and are far cheaper to catch now than after the
note is written.

## Step 6 — Write the note

**Read [references/note-writing.md](references/note-writing.md) now.** It holds the three
stages (Gap Analysis → Design Spec → Note Generation), the heading-timestamp rule, the
output rules, and the `[VERIFY]` policy.

## Step 7 — Verify, then report

```bash
python "<skill>/scripts/check_note.py" "<cwd>/lecture.md"
```

Turns the output rules into a mechanical check — headings missing their `(MM:SS)`,
heading times past the end of the recording (an invented timestamp), sections out of
time order, `^t-MM-SS` anchors, self-test sections, incomplete frontmatter. Exit code 1
means a real failure: **fix it before reporting**. Warnings are prompts to look, not
verdicts — content legitimately contains times.

Then report:

- the section structure, with each heading's time
- every `[VERIFY]`, and which terms you confirmed via WebSearch
- the `check_note.py` result

## Pacing

| Scope | Behaviour |
|---|---|
| **One recording** | Run the whole pipeline and produce the note. This is the intended one-shot use. |
| **A folder / several recordings** | Inventory everything and run Step 3 on the whole folder (seconds per file). Then **run Steps 4–7 on the shortest recording only — pass that one WAV to `transcribe.py` — show the result, and stop for confirmation.** Only after the format is approved do the rest — reporting every 5 and updating `.audio-to-notes/progress.md` as each finishes. A format problem found on note 1 costs minutes; on note 8 it costs hours. |

A single recording that fails must not abort a batch: log it, mark the row, continue.

## Guardrails

1. **Never overwrite an existing note** in the output directory — follow the collision
   policy above (ask on a single recording, skip and report in a batch).
2. **Never write into an Obsidian vault** unless `--vault` was explicitly requested.
3. Keep intermediates in `.audio-to-notes/`. Do not litter cwd.
4. Update `.audio-to-notes/progress.md` after each recording so a broken run resumes.
5. **Ask before any destructive operation** — deleting files, overwriting, anything
   involving `git`. `.audio-to-notes/` may hold the user's only copy of a transcript.
6. Code, paths, logs and error messages in **English**.
