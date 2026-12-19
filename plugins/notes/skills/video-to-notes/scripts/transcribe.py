#!/usr/bin/env python3
"""Transcribe WAV audio file(s) to timestamped Markdown + SRT using faster-whisper."""
import argparse
import datetime as dt
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def format_mmss(seconds: float) -> str:
    total = int(seconds)
    return f"{total // 60:02d}:{total % 60:02d}"


def format_srt_time(seconds: float) -> str:
    total_ms = int(round(seconds * 1000))
    hh, rem = divmod(total_ms, 3_600_000)
    mm, rem = divmod(rem, 60_000)
    ss, ms = divmod(rem, 1000)
    return f"{hh:02d}:{mm:02d}:{ss:02d},{ms:03d}"


def collect_audio(input_path: Path) -> list[Path]:
    if input_path.is_file():
        return [input_path]
    return sorted(input_path.rglob("*.wav"))


def transcribe_one(model, audio_path: Path, root: Path, out_root: Path, language: str, log_path: Path,
                    overwrite: bool) -> int | None:
    rel_dir = audio_path.parent.relative_to(root) if root.is_dir() else Path(".")
    out_dir = out_root / rel_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    md_path = out_dir / f"{audio_path.stem.strip()}.md"
    srt_path = out_dir / f"{audio_path.stem.strip()}.srt"

    if md_path.exists() and srt_path.exists() and not overwrite:
        print(f"[skip] {md_path} already exists")
        return None

    segments, info = model.transcribe(str(audio_path), language=language, vad_filter=True)

    md_lines = []
    srt_lines = []
    count = 0
    for i, seg in enumerate(segments, start=1):
        count += 1
        text = seg.text.strip()
        md_lines.append(f"[{format_mmss(seg.start)}] {text}")
        srt_lines.append(str(i))
        srt_lines.append(f"{format_srt_time(seg.start)} --> {format_srt_time(seg.end)}")
        srt_lines.append(text)
        srt_lines.append("")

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
                    "Loads the model once and loops over all input files."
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

    audio_files = collect_audio(args.input)
    if not audio_files:
        print(f"No .wav files found under {args.input}", file=sys.stderr)
        sys.exit(1)

    from faster_whisper import WhisperModel

    print(f"Loading model {args.model} (device={args.device}, compute_type={args.compute_type})...")
    model = WhisperModel(args.model, device=args.device, compute_type=args.compute_type)

    root = args.input if args.input.is_dir() else args.input.parent
    for audio_path in audio_files:
        print(f"[transcribe] {audio_path.name}")
        try:
            count = transcribe_one(model, audio_path, root, args.output_dir, args.language, args.log_file,
                                    args.overwrite)
            if count is not None:
                print(f"  -> {count} segments")
        except Exception as exc:
            print(f"[error] failed to transcribe {audio_path.name}: {exc}", file=sys.stderr)
            args.log_file.parent.mkdir(parents=True, exist_ok=True)
            with open(args.log_file, "a", encoding="utf-8") as f:
                f.write(f"{dt.datetime.now().isoformat(timespec='seconds')}\t{audio_path.name}\tERROR: {exc}\n")


if __name__ == "__main__":
    main()
