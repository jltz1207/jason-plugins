#!/usr/bin/env python3
"""Transcribe WAV audio file(s) to timestamped Markdown + SRT using faster-whisper."""
from __future__ import annotations

import argparse
import datetime as dt
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

# Print a progress line at most this often (seconds of wall-clock time). Output is
# flushed so it shows up when stdout is redirected (run_in_background).
PROGRESS_EVERY = 60


def format_timestamp(seconds: float) -> str:
    """MM:SS below one hour, H:MM:SS from one hour on — the same form note headings use,
    so a heading time can be copied from a transcript line verbatim."""
    total = int(seconds)
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def format_srt_time(seconds: float) -> str:
    total_ms = int(round(seconds * 1000))
    hh, rem = divmod(total_ms, 3_600_000)
    mm, rem = divmod(rem, 60_000)
    ss, ms = divmod(rem, 1000)
    return f"{hh:02d}:{mm:02d}:{ss:02d},{ms:03d}"


def collect_audio(input_path: Path, out_root: Path) -> list[Path]:
    if input_path.is_file():
        return [input_path]
    out_resolved = out_root.resolve()
    files = []
    for p in input_path.rglob("*.wav"):
        # Skip hidden folders (e.g. a nested .audio-to-notes/ left by an older run) and the
        # output tree itself, so a re-run never re-transcribes a stray copy.
        if any(part.startswith(".") for part in p.relative_to(input_path).parts[:-1]):
            continue
        try:
            p.resolve().relative_to(out_resolved)
            continue
        except ValueError:
            pass
        files.append(p)
    return sorted(files)


def transcribe_one(model, audio_path: Path, root: Path, out_root: Path, language: str, log_path: Path,
                   overwrite: bool) -> int | None:
    rel_dir = audio_path.parent.relative_to(root) if root.is_dir() else Path(".")
    out_dir = out_root / rel_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    md_path = out_dir / f"{audio_path.stem.strip()}.md"
    srt_path = out_dir / f"{audio_path.stem.strip()}.srt"

    if md_path.exists() and srt_path.exists() and not overwrite:
        print(f"[skip] {md_path} already exists", flush=True)
        return None

    segments, info = model.transcribe(str(audio_path), language=language, vad_filter=True)
    total = info.duration or 0

    md_lines = []
    srt_lines = []
    count = 0
    started = last_report = time.monotonic()
    for i, seg in enumerate(segments, start=1):
        count += 1
        text = seg.text.strip()
        md_lines.append(f"[{format_timestamp(seg.start)}] {text}")
        srt_lines.append(str(i))
        srt_lines.append(f"{format_srt_time(seg.start)} --> {format_srt_time(seg.end)}")
        srt_lines.append(text)
        srt_lines.append("")

        now = time.monotonic()
        if now - last_report >= PROGRESS_EVERY:
            last_report = now
            pct = f"{seg.end / total:.0%}" if total else "?"
            print(f"  [progress] {format_timestamp(seg.end)} / {format_timestamp(total)} ({pct}), "
                  f"elapsed {format_timestamp(now - started)}", flush=True)

    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    srt_path.write_text("\n".join(srt_lines), encoding="utf-8")

    log_path.parent.mkdir(parents=True, exist_ok=True)
    with open(log_path, "a", encoding="utf-8") as f:
        f.write(
            f"{dt.datetime.now().isoformat(timespec='seconds')}\t"
            f"{audio_path.name}\tsegments={count}\tlang={info.language}\n"
        )

    return count


def main():
    parser = argparse.ArgumentParser(
        description="Transcribe WAV audio file(s) to timestamped Markdown + SRT via faster-whisper. "
                    "Loads the model once and loops over all input files. "
                    "Exit code 1 if any file failed."
    )
    parser.add_argument("input", type=Path, help="WAV file, or directory to scan recursively for .wav files")
    parser.add_argument("-o", "--output-dir", type=Path, default=Path("transcripts"),
                        help="Output root directory for .md/.srt (default: ./transcripts). "
                             "When input is a directory, subdirectory structure is mirrored.")
    parser.add_argument("--language", default="yue", help="Spoken language code for whisper (default: yue)")
    parser.add_argument("--model", default="large-v3", help="faster-whisper model name (default: large-v3)")
    parser.add_argument("--device", default="cpu", choices=["cpu", "cuda"], help="Compute device (default: cpu)")
    parser.add_argument("--compute-type", default="int8",
                        help="Compute type, e.g. int8 for CPU or float16 for GPU (default: int8)")
    parser.add_argument("--log-file", type=Path, default=Path("logs/transcribe.log"),
                        help="Append-only log file (default: ./logs/transcribe.log)")
    parser.add_argument("--overwrite", action="store_true", help="Re-transcribe even if output already exists")
    args = parser.parse_args()

    audio_files = collect_audio(args.input, args.output_dir)
    if not audio_files:
        print(f"No .wav files found under {args.input}", file=sys.stderr)
        sys.exit(1)

    from faster_whisper import WhisperModel

    print(f"Loading model {args.model} (device={args.device}, compute_type={args.compute_type})...", flush=True)
    model = WhisperModel(args.model, device=args.device, compute_type=args.compute_type)

    root = args.input if args.input.is_dir() else args.input.parent
    failed = 0
    for audio_path in audio_files:
        print(f"[transcribe] {audio_path.name}", flush=True)
        try:
            count = transcribe_one(model, audio_path, root, args.output_dir, args.language, args.log_file,
                                   args.overwrite)
            if count is not None:
                print(f"  -> {count} segments", flush=True)
        except Exception as exc:
            failed += 1
            print(f"[error] failed to transcribe {audio_path.name}: {exc}", file=sys.stderr, flush=True)
            args.log_file.parent.mkdir(parents=True, exist_ok=True)
            with open(args.log_file, "a", encoding="utf-8") as f:
                f.write(f"{dt.datetime.now().isoformat(timespec='seconds')}\t{audio_path.name}\tERROR: {exc}\n")

    print(f"Done. {len(audio_files) - failed} succeeded, {failed} failed.", flush=True)
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
