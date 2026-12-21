# Pipeline reference

Script flags, thresholds, speed, and the gotchas that are **already fixed** in the
bundled scripts. Load this before running anything.

## Scripts

All five live in `scripts/`, each has `--help`, each accepts a **single file or a whole
directory** (recursed), and each is **idempotent**. Existing outputs are skipped, so a
run that dies halfway resumes by being run again.

| Script | Does | Typical cost |
|---|---|---|
| `extract_audio.py` | ffmpeg → 16 kHz mono `pcm_s16le` WAV | seconds per video |
| `extract_slides.py` | scene-change + periodic keyframes, deduped | ~1 min per hour of video |
| `transcribe.py` | faster-whisper → `{stem}.md` + `{stem}.srt` | **~1.3× real time on CPU** |
| `extract_frame_at.py` | single frames at exact timestamps | instant |
| `embed_images.py` | inline `![[...]]` as base64 JPEG | instant |

### Flags worth knowing

```bash
# audio
extract_audio.py <in> -o DIR [--overwrite]

# slides
extract_slides.py <in> -o DIR [--threshold 0.3] [--select-interval 60] \
                  [--dedup-threshold 0.0008] [--no-dedup] [--overwrite]

# transcript
transcribe.py <in> -o DIR [--language yue] [--model large-v3] \
              [--device cpu|cuda] [--compute-type int8|float16] [--overwrite]

# a frame the sampler missed
extract_frame_at.py <video> -o DIR --at 07:38 [--at 12:05 ...]     # SS, MM:SS or HH:MM:SS

# inline images into a finished note
embed_images.py <note.md> [--work-dir DIR] [--width 1280] [--quality 80]

# check a finished note against the output rules
check_note.py <note.md> [--max-mb 2.5]
```

## Choosing `--threshold` for slides

| Content | Threshold |
|---|---|
| Screencast with real cuts (web UI, switching apps) | `0.3` |
| Lecture/slide video, gradual annotation, burned-in subtitles | `0.1` |

Run `0.3` first, then **re-run at `0.1` for any video that produced 0 or implausibly few
frames** — a 40-minute video yielding 1 frame is a failure, not a result. Use
`--overwrite` when re-running so stale frames are cleared first.

**Expect dedup to remove very little when subtitles are burned in.** The changing
subtitle makes every frame differ; that is correct behaviour, not a bug. The consequence
is real: a 55-minute video yields ~60 frames, which is what the note stage has to look
at. Tell the user the frame counts so the cost is visible.

## Speed

| Device | Settings | Throughput |
|---|---|---|
| CPU | `--compute-type int8` | **~1.3× real time** — 3 h of audio ≈ 4 h |
| CUDA | `--device cuda --compute-type float16` | many times faster |

The first run downloads ~3 GB of `large-v3` weights. Locking the screen does not pause
it; **sleep/hibernate does** — worth mentioning for overnight runs. Always background it
(`run_in_background`) and give the user the ETA up front.

## Filling a gap later

When a note needs a moment the sampler missed, `extract_frame_at.py` drops the frame into
the same slides folder with the same `NNNN_tMM-SS.png` naming, so nothing downstream
changes and `embed_images.py` handles it unchanged.

## Gotchas already fixed — do not "fix" these again

Preserve them if you ever edit the scripts.

- **Trailing-space filenames** (`"1.1 判斷趨勢 .mp4"`): Windows silently strips trailing
  spaces when creating *directories* but keeps them in *file* names, so an un-stripped
  path passes `exists()` yet fails `scandir()`. All output stems are `.strip()`ed. This
  is also why `transcripts/` may hold both `"1.1 判斷趨勢.md"` and
  `"1.1 判斷趨勢 .md"` — **`ls` before assuming a filename.**
- **Console encoding**: Windows defaults to cp1252 and dies printing CJK filenames. Every
  script reconfigures stdout/stderr to UTF-8, and `subprocess.run` passes
  `encoding="utf-8", errors="replace"` so ffmpeg's stderr cannot crash a reader thread.
- **ffmpeg 9 removed `-vsync`** — the scripts use `-fps_mode vfr`.
- **Corrupt AAC packets** silently shorten the WAV and shift every later timestamp (~3%
  loss spread through the file). `extract_audio.py` passes
  `-af aresample=async=1:first_pts=0` to pad those gaps with silence so the WAV timeline
  still matches the video. No-op on clean input.
- **`--overwrite` clears old PNGs first**, otherwise a stale `0001_t00-00.png` blocks the
  rename of the new `0001.png` and leaves an untimestamped orphan.
- **Dedup runs after the timestamp rename, never before.** The rename pairs PNGs to
  `showinfo` timestamps *by position*; deleting a frame first shifts every later frame
  onto the wrong timestamp.
- **Dedup compares against the last KEPT frame, not the previous frame.** A chart
  annotated stroke by stroke produces per-step diffs below threshold; anchoring on the
  last kept frame lets the change accumulate until a frame is kept. Comparing to the
  previous frame would silently discard the entire annotation sequence.
- **Dedup uses a downscaled changed-pixel fraction, not a perceptual hash.** dHash/aHash
  compress a 1920×1200 chart to 8×8 — a newly drawn trendline can change zero bits, which
  is exactly the failure that matters here. The `--dedup-threshold 0.0008` default was
  validated against real keyframes: true duplicates scored `0.00000` while the nearest
  genuine content change scored `0.098`, a ~120× margin.
- **The scene selector starts with `eq(n,0)`.** Without that seed, `prev_selected_t` is
  NaN until something is selected, so the periodic floor never fires on a lecture whose
  scene score never clears the threshold — those videos yielded zero frames while ffmpeg
  still exited 0.

## Environment

```bash
ffmpeg -version          # ffmpeg + ffprobe
python --version         # 3.9+
nvidia-smi               # absent = CPU only
pip show faster-whisper  # plus Pillow + numpy for slide dedup
```

**Never install large packages yourself** — report the install command and let the user
run it.

> **Windows PATH trap.** After `winget install Gyan.FFmpeg`, a shell that was already
> running keeps the old PATH, so `ffmpeg` looks missing when it installed fine. Check
> `%LOCALAPPDATA%\Microsoft\WinGet\Links\ffmpeg.exe` directly before concluding anything
> is wrong, and prefix commands with that directory for the rest of the session.
