#!/usr/bin/env python3
"""Grab single frames from a video at exact timestamps.

Companion to extract_slides.py. That script samples a video without knowing what is
being said; this one is for when you are writing a note, hit a passage that clearly
needs a picture ("看這裡", "這個位置"), and the sampled frames do not cover it. Give
it the transcript timestamp and it pulls that exact frame into the same slides folder,
following the same NNNN_tMM-SS.png naming, so embed_images.py handles it unchanged.

Usage:
    python scripts/extract_frame_at.py "<video.mp4>" --at 07:38
    python scripts/extract_frame_at.py "<video.mp4>" --at 7:38 --at 12:05 --at 1:02:17
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

EXISTING_INDEX = re.compile(r"^(\d{4})")


def parse_timestamp(value: str) -> float:
    """Accept SS, MM:SS or HH:MM:SS (fractional seconds allowed)."""
    parts = value.split(":")
    if len(parts) > 3:
        raise argparse.ArgumentTypeError(f"invalid timestamp: {value}")
    try:
        numbers = [float(p) for p in parts]
    except ValueError:
        raise argparse.ArgumentTypeError(f"invalid timestamp: {value}") from None
    seconds = 0.0
    for number in numbers:
        seconds = seconds * 60 + number
    return seconds


def next_index(out_dir: Path) -> int:
    indices = [
        int(match.group(1))
        for png in out_dir.glob("*.png")
        if (match := EXISTING_INDEX.match(png.name))
    ]
    return max(indices, default=0) + 1


def extract_at(video_path: Path, out_dir: Path, seconds: float, index: int) -> Path | None:
    mm, ss = divmod(int(seconds), 60)
    out_path = out_dir / f"{index:04d}_t{mm:02d}-{ss:02d}.png"
    if out_path.exists():
        print(f"[skip] {out_path.name} already exists")
        return out_path

    cmd = [
        "ffmpeg", "-y",
        "-ss", str(seconds),
        "-i", str(video_path),
        "-frames:v", "1",
        str(out_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode != 0 or not out_path.exists():
        # ffmpeg exits 0 with an empty output when the seek lands past the end of the video,
        # so a missing file is the real signal. Its banner is far too noisy to dump whole.
        duration = re.search(r"Duration: (\d+:\d+:\d+)", result.stderr)
        hint = f" (video is only {duration.group(1)} long)" if duration else ""
        print(f"[error] no frame at {mm:02d}:{ss:02d}{hint}", file=sys.stderr)
        out_path.unlink(missing_ok=True)
        return None
    print(f"[ok] {mm:02d}:{ss:02d} -> {out_path}")
    return out_path


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                      formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("video", type=Path, help="Video file to grab frames from")
    parser.add_argument("--at", type=parse_timestamp, action="append", required=True, metavar="TIME",
                         help="Timestamp to grab, as SS, MM:SS or HH:MM:SS. Repeat for several frames")
    parser.add_argument("-o", "--output-dir", type=Path, default=Path("slides"),
                         help="Output root directory (default: ./slides). Frames land in the "
                              "subfolder named after the video, alongside extract_slides.py output")
    args = parser.parse_args()

    if not args.video.is_file():
        print(f"Video not found: {args.video}", file=sys.stderr)
        sys.exit(1)

    out_dir = args.output_dir / args.video.stem.strip()
    out_dir.mkdir(parents=True, exist_ok=True)

    index = next_index(out_dir)
    failed = 0
    for seconds in args.at:
        if extract_at(args.video, out_dir, seconds, index):
            index += 1
        else:
            failed += 1

    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
