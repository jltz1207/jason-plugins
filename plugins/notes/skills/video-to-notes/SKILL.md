---
name: video-to-notes
description: Turn a video (or a folder of videos) into a structured Obsidian note, end to end — extract audio, transcribe with timestamps via faster-whisper, sample slide keyframes, then write the note with embedded images and mermaid diagrams. Use when the user runs /video-to-notes, or says "把影片轉成筆記", "影片轉逐字稿再寫 note", "transcribe this mp4 and write notes", "generate notes from this video", "把這個資料夾的影片做成筆記". Also usable for only part of the pipeline (transcript only, slides only) via --stage.
argument-hint: <video-or-folder> [-o OUT_DIR] [--lang yue|zh|en] [--no-slides] [--stage audio|slides|transcript|note]
---

# Video → Note

One skill for the whole pipeline:

```
video.mp4 → audio.wav → transcript (+timestamps) → keyframes → note.md
```

Everything the pipeline needs is bundled in this skill's `scripts/` — nothing to
install there. Every script is **idempotent** (re-running skips work already done),
so an interrupted run resumes by simply being run again.

**Two reference files carry the detail. Load them when you reach that stage:**

| File | Load it before |
|---|---|
| [references/pipeline.md](references/pipeline.md) | running any script — flags, thresholds, speed numbers, and the gotchas already fixed |
| [references/note-writing.md](references/note-writing.md) | writing any note — the four stages and every output rule |

Loading `note-writing.md` is **not optional** before stage 4. The note rules are
specific and a plausible-looking note that ignores them is wasted work.

## The one thing to get right up front

Transcription is the bottleneck by an order of magnitude: on CPU, `large-v3` runs at
roughly **1.3× real time**, and the first run also downloads ~3 GB of model weights.
A 60-minute video is ~80 minutes of transcription. So:

- **Quote the user an ETA before starting** — get durations via `ffprobe` first (Step 2).
- **Run the transcription with `run_in_background`.** Never block on it.
- On a folder, do **one video end to end** and stop for confirmation before the rest.

## Output layout

The note lands **in the current working directory**; everything else goes in a hidden
`.video-to-notes/` folder beside it, so cwd is never flooded with hundreds of MB of
WAVs and PNGs:

```
<cwd>/
  123.md                      <- the finished note
  .video-to-notes/
    audio/123.wav
    transcripts/123.md|.srt
    slides/123/0001_t00-00.png
    logs/transcribe.log
    progress.md
```

### Flags

| Flag | Effect |
|---|---|
| `-o OUT_DIR` | Put the note in `OUT_DIR` instead of cwd; `.video-to-notes/` moves with it |
| `--lang yue\|zh\|en` | Spoken language for Whisper (default in this project: `yue`) |
| `--no-slides` | Skip keyframe extraction (talking-head / audio-only content) |
| `--stage audio\|slides\|transcript\|note` | Stop after the named stage. `--stage transcript` is the transcript-only run; `--stage note` reuses an existing transcript |
| `--vault DIR` | **Only on an explicit request.** Copy the finished note into `DIR` (an Obsidian vault). Never assume it. |

`--stage` and `--no-slides` are executed by simply not running the later steps — the
scripts are independent, so skipping is free and re-running is safe.

> **Collision policy.** If `<cwd>/123.md` already exists, **do not overwrite it** —
> stop and ask the user. A note is the one artifact here that may have been edited by
> hand. The intermediate stages are safe to re-run: they skip existing files.

## Step 1 — Settle the inputs

The invocation argument (`$ARGUMENTS`) is the video or folder. `C://123.mp4` and
`"C:\path with spaces\123.mp4"` both occur — normalise doubled slashes, strip quotes,
and verify the path resolves before going further.

Ask only for what you cannot infer:

| Setting | How to settle it |
|---|---|
| **Spoken language** | Whisper code: `yue` Cantonese, `zh` Mandarin, `en` English. **Cantonese is routinely mis-set to `zh`** — if the filenames are Traditional Chinese, or the source is Hong Kong, use `yue`. When genuinely unsure, ask; a wrong language wrecks the whole transcript. |
| **Slides?** | `--no-slides` for talking-head / audio-only content. Default on — it is cheap (~1 min per hour of video) and a note without the screen misses everything the speaker pointed at. |
| **Note output language** | Default: **繁體中文** body, technical terms kept in English. Not the same thing as the spoken language — see `note-writing.md`. |
| **Multiple videos** | A folder, or several paths. Confirm the scope, then follow the pacing rule below. |

## Step 2 — Environment + inventory

Check, and report what is missing with the exact install command — **never install
large packages yourself**:

```bash
ffmpeg -version          # ffmpeg + ffprobe
python --version         # 3.9+
nvidia-smi               # absent = CPU only, so the 1.3x real-time figure applies
pip show faster-whisper  # transcription; Pillow + numpy for the slide dedup
```

Then build an inventory (`ffprobe` duration + size, sorted by name) and **use it to
quote the ETA**. Write it to `.video-to-notes/inventory.md`.

> **Windows PATH trap.** After `winget install Gyan.FFmpeg`, a shell that was already
> running keeps the old PATH, so `ffmpeg` looks missing when it installed fine. Check
> `%LOCALAPPDATA%\Microsoft\WinGet\Links\ffmpeg.exe` directly before concluding
> anything is wrong, and use that directory for the rest of the session.

## Step 3 — Audio (seconds per video)

```bash
python "<skill>/scripts/extract_audio.py" "<video-or-folder>" -o .video-to-notes/audio
```

16 kHz mono `pcm_s16le` WAV, which is what Whisper wants.

## Step 4 — Keyframes (~1 min per hour of video)

Skip when `--no-slides`.

```bash
python "<skill>/scripts/extract_slides.py" "<video-or-folder>" -o .video-to-notes/slides --threshold 0.3
```

Frames land at `slides/{stem}/NNNN_tMM-SS.png`. **Never rename away the `tMM-SS`
suffix** — it is the only thing mapping a picture back to a passage of transcript.

Run `0.3` first; **re-run at `0.1 --overwrite` for any video that produced 0 or
implausibly few frames** (a 40-minute video yielding 1 frame is a failure, not a
result). Report the frame counts — they are what the note stage has to work with.

## Step 5 — Transcribe (SLOW — background it)

```bash
python "<skill>/scripts/transcribe.py" .video-to-notes/audio -o .video-to-notes/transcripts \
  --language yue --device cpu --compute-type int8
```

Writes `transcripts/{stem}.md` (one `[MM:SS] text` line per segment) plus `.srt`, and
appends to `logs/transcribe.log`. Loads the model once and loops over every file.

**Run this with `run_in_background`** and tell the user the ETA. With CUDA use
`--device cuda --compute-type float16`. Locking the screen does not pause it;
**sleep/hibernate does** — worth saying for overnight runs.

If the scope is transcript-only, stop here and report.

## Step 6 — Write the note

**Read [references/note-writing.md](references/note-writing.md) now.** It holds the
four stages (Gap Analysis → Slide Review → Design Spec → Note Generation), the output
rules, the image rules, and the `[VERIFY]` policy.

```bash
python "<skill>/scripts/extract_frame_at.py" "<video>" -o .video-to-notes/slides --at 07:38
```

Run that mid-stage when a passage clearly points at the screen ("你看這裡", "呢個就係")
and no sampled frame covers it — better to pull a frame and not use it than to leave a
section that needed a picture without one. Then inline the images, which is what makes
the note readable outside a vault:

```bash
python "<skill>/scripts/embed_images.py" "<cwd>/123.md" --work-dir .video-to-notes
```

The `--work-dir` is required here: the draft's `![[slides/...]]` wikilinks are relative
to `.video-to-notes/`, not to cwd.

## Step 7 — Verify, then report

```bash
python "<skill>/scripts/check_note.py" "<cwd>/123.md"
```

This turns the output rules into a mechanical check — stray `^t-MM-SS` anchors,
self-test sections, un-inlined wikilinks, dangling image labels, incomplete
frontmatter, images missing their explanation blockquote, size blowout. Exit code 1
means a real failure: **fix it before reporting**. Warnings are prompts to look, not
verdicts — content legitimately contains times.

Then report, and **do not paste the whole note** (it contains base64 and floods the
terminal):

- the section structure
- **which images you embedded and why those ones**
- every `[VERIFY]`
- the `check_note.py` result

## Pacing

| Scope | Behaviour |
|---|---|
| **One video** | Run the whole pipeline and produce the note. This is the intended one-shot use. |
| **A folder / several videos** | Inventory everything, then **run the shortest one end to end, show the result, and stop for confirmation.** Only after the format is approved do the rest — reporting every 5 and updating `.video-to-notes/progress.md` as each finishes. A format problem found on note 1 costs minutes; on note 8 it costs hours. |

A single video that fails must not abort a batch: log it, mark the row, continue.

## Guardrails

1. **Never overwrite an existing note** in the output directory — skip and say so.
2. **Never write into an Obsidian vault.** Moving notes into a vault is a separate
   step that needs an explicit request. `--vault DIR` exists for that, and only then.
3. Keep intermediates in `.video-to-notes/`. Do not litter cwd.
4. Update `.video-to-notes/progress.md` after each video so a broken run resumes.
5. **Ask before any destructive operation** — deleting files, overwriting, anything
   involving `git`. `.video-to-notes/` may hold the user's only copy of a transcript.
6. Code, paths, logs and error messages in **English**.
