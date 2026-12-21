# Pipeline reference

Script flags, speed, and the gotchas that are **already fixed** in the bundled scripts.
Load this before running anything.

## Scripts

All three live in `scripts/`, each has `--help`, the first two accept a **single file or
a whole directory** (recursed), and both are **idempotent**. Existing outputs are
skipped, so a run that dies halfway resumes by being run again.

| Script | Does | Typical cost |
|---|---|---|
| `extract_audio.py` | ffmpeg → 16 kHz mono `pcm_s16le` WAV | seconds per file |
| `transcribe.py` | faster-whisper → `{stem}.md` + `{stem}.srt` | **~1.3× the audio length on CPU** |
| `check_note.py` | checks a finished note against the output rules | instant |

Accepted inputs: `.mp3 .m4a .aac .wav .flac .ogg .opus .wma .webm`, plus
`.mp4 .mkv .mov .avi` (the audio track is used; `-vn` drops video).

### Flags

```bash
# audio
extract_audio.py <in> -o DIR [--overwrite]

# transcript
transcribe.py <in> -o DIR [--language yue] [--model large-v3] \
              [--device cpu|cuda] [--compute-type int8|float16] \
              [--log-file FILE] [--overwrite]

# check a finished note
check_note.py <note.md>
```

`transcribe.py` defaults `--log-file` to `./logs/transcribe.log` relative to where it is
run — pass `--log-file .audio-to-notes/logs/transcribe.log` so it does not create a
`logs/` folder in the user's cwd.

## Speed

| Device | Settings | Throughput |
|---|---|---|
| CPU | `--compute-type int8` | **~1.3× the audio length** — 3 h of audio ≈ 4 h |
| CUDA | `--device cuda --compute-type float16` | many times faster |

(Model download, backgrounding and the sleep/hibernate caveat: see SKILL.md Step 4.)

`transcribe.py` prints a `[progress]` line about once a minute (flushed, so it shows in
background output) and exits **1 if any file failed** — a failure is logged and the
batch continues, so check the exit code rather than assuming success.

## Gotchas already fixed — do not "fix" these again

Preserve them if you ever edit the scripts.

- **Trailing-space filenames** (`"1.1 判斷趨勢 .mp3"`): Windows silently strips trailing
  spaces when creating *directories* but keeps them in *file* names, so an un-stripped
  path passes `exists()` yet fails `scandir()`. All output stems are `.strip()`ed —
  **`ls` before assuming a filename.**
- **Console encoding**: Windows defaults to cp1252 and dies printing CJK filenames. Every
  script reconfigures stdout/stderr to UTF-8, and `subprocess.run` passes
  `encoding="utf-8", errors="replace"` so ffmpeg's stderr cannot crash a reader thread.
- **Corrupt AAC packets** silently shorten the WAV and shift every later timestamp (~3%
  loss spread through the file) — and in an audio note, the heading timestamps are the
  whole point. `extract_audio.py` passes `-af aresample=async=1:first_pts=0` to pad those
  gaps with silence so the WAV timeline still matches the source. No-op on clean input.
- **Input WAVs are still re-encoded**, never passed through: recordings arrive at 44.1 or
  48 kHz stereo, and the async fix applies to any container.
- **Input == output guard**: pointing `extract_audio.py` at a WAV already inside the
  output folder is skipped, rather than letting one ffmpeg call read and truncate the
  same file.
- **No recursion into our own output**: when the input folder contains the output folder
  (recordings in cwd, outputs in `cwd/.audio-to-notes/`), both scripts skip the output
  tree and any hidden (`.`-prefixed) folder. Without this a second run re-extracts its own
  WAVs into `.audio-to-notes/audio/.audio-to-notes/audio/…` and re-transcribes them.
- **Timestamps past one hour** are written `H:MM:SS` (`[1:02:17]`), not `[62:17]`, so a
  note heading can copy a transcript time verbatim and `check_note.py` accepts it.

Environment checks and the Windows PATH trap: see SKILL.md Step 2.
