#!/usr/bin/env python3
"""Extract 16kHz mono PCM WAV audio from audio or video file(s) using ffmpeg."""
import argparse
import subprocess
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

AUDIO_EXTS = {".mp3", ".m4a", ".aac", ".wav", ".flac", ".ogg", ".opus", ".wma", ".webm"}
VIDEO_EXTS = {".mp4", ".mkv", ".mov", ".avi"}
MEDIA_EXTS = AUDIO_EXTS | VIDEO_EXTS


def _is_excluded(path: Path, root: Path, out_root: Path) -> bool:
    """True for our own outputs and anything under a hidden folder (e.g. .audio-to-notes/).

    Without this, running on a folder that contains the output dir picks up the WAVs we
    wrote last time and re-extracts them into a nested copy of the output tree.
    """
    resolved = path.resolve()
    try:
        resolved.relative_to(out_root.resolve())
        return True
    except ValueError:
        pass
    return any(part.startswith(".") for part in path.relative_to(root).parts[:-1])


def collect_media(input_path: Path, out_root: Path) -> list[Path]:
    if input_path.is_file():
        return [input_path]
    return sorted(
        p for p in input_path.rglob("*")
        if p.is_file() and p.suffix.lower() in MEDIA_EXTS and not _is_excluded(p, input_path, out_root)
    )


def extract_one(media_path: Path, root: Path, out_root: Path, overwrite: bool) -> bool:
    rel_dir = media_path.parent.relative_to(root) if root.is_dir() else Path(".")
    out_dir = out_root / rel_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    wav_path = out_dir / f"{media_path.stem.strip()}.wav"

    # A WAV already sitting in the output folder would otherwise be read and written by
    # the same ffmpeg call, truncating it. It is our own earlier output: leave it.
    if wav_path.resolve() == media_path.resolve():
        print(f"[skip] {wav_path} is the input itself")
        return True

    if wav_path.exists() and not overwrite:
        print(f"[skip] {wav_path} already exists")
        return True

    # Input WAVs are re-encoded too: recordings arrive at 44.1/48 kHz stereo, and the
    # async fix below applies to any container, not just video.
    cmd = [
        "ffmpeg", "-y" if overwrite else "-n",
        "-i", str(media_path),
        # Some source files carry corrupt AAC packets. The decoder drops them, which
        # silently shortens the output and shifts every later timestamp (seen as a ~3%
        # loss spread through the file). async=1 pads those gaps with silence so the
        # WAV timeline still matches the source. No-op on clean input.
        "-af", "aresample=async=1:first_pts=0",
        "-vn",
        "-ar", "16000",
        "-ac", "1",
        "-c:a", "pcm_s16le",
        str(wav_path),
    ]
    print(f"[run] {media_path.name} -> {wav_path}")
    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode != 0:
        print(f"[error] ffmpeg failed for {media_path.name}:\n{result.stderr}", file=sys.stderr)
        return False
    return True


def main():
    parser = argparse.ArgumentParser(
        description="Extract 16kHz mono WAV audio from audio or video file(s) via ffmpeg. "
                    "Idempotent: skips existing WAV files."
    )
    parser.add_argument("input", type=Path,
                        help="Audio/video file, or directory to scan recursively for media files")
    parser.add_argument("-o", "--output-dir", type=Path, default=Path("audio"),
                         help="Output root directory for WAV files (default: ./audio). "
                              "When input is a directory, subdirectory structure is mirrored.")
    parser.add_argument("--overwrite", action="store_true", help="Re-extract even if the WAV already exists")
    args = parser.parse_args()

    files = collect_media(args.input, args.output_dir)
    if not files:
        print(f"No audio or video files found under {args.input}", file=sys.stderr)
        sys.exit(1)

    root = args.input if args.input.is_dir() else args.input.parent
    ok = fail = 0
    for media in files:
        if extract_one(media, root, args.output_dir, args.overwrite):
            ok += 1
        else:
            fail += 1

    print(f"Done. {ok} succeeded, {fail} failed.")
    if fail:
        sys.exit(1)


if __name__ == "__main__":
    main()
