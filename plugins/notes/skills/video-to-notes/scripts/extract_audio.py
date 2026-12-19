#!/usr/bin/env python3
"""Extract 16kHz mono PCM WAV audio from video file(s) using ffmpeg."""
import argparse
import subprocess
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

VIDEO_EXTS = {".mp4", ".mkv", ".mov", ".avi"}


def collect_videos(input_path: Path) -> list[Path]:
    if input_path.is_file():
        return [input_path]
    return sorted(p for p in input_path.rglob("*") if p.suffix.lower() in VIDEO_EXTS)


def extract_one(video_path: Path, root: Path, out_root: Path, overwrite: bool) -> bool:
    rel_dir = video_path.parent.relative_to(root) if root.is_dir() else Path(".")
    out_dir = out_root / rel_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    wav_path = out_dir / f"{video_path.stem.strip()}.wav"

    if wav_path.exists() and not overwrite:
        print(f"[skip] {wav_path} already exists")
        return True

    cmd = [
        "ffmpeg", "-y" if overwrite else "-n",
        "-i", str(video_path),
        # Some source files carry corrupt AAC packets. The decoder drops them, which
        # silently shortens the output and shifts every later timestamp (seen as a ~3%
        # loss spread through the file). async=1 pads those gaps with silence so the
        # WAV timeline still matches the video. No-op on clean input.
        "-af", "aresample=async=1:first_pts=0",
        "-ar", "16000",
        "-ac", "1",
        "-c:a", "pcm_s16le",
        str(wav_path),
    ]
    print(f"[run] {video_path.name} -> {wav_path}")
    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode != 0:
        print(f"[error] ffmpeg failed for {video_path.name}:\n{result.stderr}", file=sys.stderr)
        return False
    return True


def main():
    parser = argparse.ArgumentParser(
        description="Extract 16kHz mono WAV audio from video file(s) via ffmpeg. Idempotent: skips existing WAV files."
    )
    parser.add_argument("input", type=Path, help="Video file, or directory to scan recursively for videos")
    parser.add_argument("-o", "--output-dir", type=Path, default=Path("audio"),
                         help="Output root directory for WAV files (default: ./audio). "
                              "When input is a directory, subdirectory structure is mirrored.")
    parser.add_argument("--overwrite", action="store_true", help="Re-extract even if the WAV already exists")
    args = parser.parse_args()

    videos = collect_videos(args.input)
    if not videos:
        print(f"No video files found under {args.input}", file=sys.stderr)
        sys.exit(1)

    root = args.input if args.input.is_dir() else args.input.parent
    ok = fail = 0
    for video in videos:
        if extract_one(video, root, args.output_dir, args.overwrite):
            ok += 1
        else:
            fail += 1

    print(f"Done. {ok} succeeded, {fail} failed.")
    if fail:
        sys.exit(1)


if __name__ == "__main__":
    main()
