#!/usr/bin/env python3
"""Extract keyframes from video file(s) via ffmpeg, filenames tagged with timestamp.

Frames are selected on scene changes, plus a periodic floor so that a stretch of
video with no hard cut (a presenter gradually annotating a chart) still gets
covered. Near-identical frames are then dropped so the extra coverage does not
bury the reader in duplicates of a static screen.
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

VIDEO_EXTS = {".mp4", ".mkv", ".mov", ".avi"}

# Dedup works on a heavily downscaled grayscale copy: each cell averages a 16-pixel
# block of a 1920x1200 frame. A hand-drawn annotation lights up enough cells to clear
# PIXEL_DELTA, while codec noise on a static screen averages away to nothing.
DEDUP_SIZE = (480, 300)
PIXEL_DELTA = 16


def collect_videos(input_path: Path) -> list[Path]:
    if input_path.is_file():
        return [input_path]
    return sorted(p for p in input_path.rglob("*") if p.suffix.lower() in VIDEO_EXTS)


def rename_with_timestamps(out_dir: Path, ffmpeg_stderr: str) -> None:
    times = re.findall(r"pts_time:([\d.]+)", ffmpeg_stderr)
    pngs = sorted(out_dir.glob("[0-9]" * 4 + ".png"))
    if len(pngs) != len(times):
        print(f"[warn] {len(pngs)} frames but {len(times)} showinfo timestamps; "
              f"{abs(len(pngs) - len(times))} will be left untagged", file=sys.stderr)
    for png, t in zip(pngs, times):
        seconds = float(t)
        mm, ss = divmod(int(seconds), 60)
        new_path = out_dir / f"{png.stem}_t{mm:02d}-{ss:02d}{png.suffix}"
        if not new_path.exists():
            png.rename(new_path)


def _fingerprint(path: Path) -> np.ndarray:
    with Image.open(path) as im:
        gray = im.convert("L").resize(DEDUP_SIZE, Image.BOX)
    return np.asarray(gray, dtype=np.int16)


def _changed_fraction(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.mean(np.abs(a - b) > PIXEL_DELTA))


def dedup_frames(out_dir: Path, threshold: float) -> int:
    """Drop frames that differ from the last kept frame by less than `threshold`.

    Comparing against the last *kept* frame rather than the previous one matters:
    a chart annotated stroke by stroke produces per-step diffs below the threshold,
    but measured against a frozen anchor the change accumulates until a frame is kept.
    """
    frames = sorted(out_dir.glob("*.png"))
    if len(frames) < 2:
        return 0
    kept_fp = _fingerprint(frames[0])
    removed = 0
    for frame in frames[1:]:
        fp = _fingerprint(frame)
        if _changed_fraction(kept_fp, fp) < threshold:
            frame.unlink()
            removed += 1
        else:
            kept_fp = fp
    return removed


def extract_one(video_path: Path, out_root: Path, threshold: float, overwrite: bool,
                 select_interval: float, dedup: bool, dedup_threshold: float) -> bool:
    # Windows silently strips trailing spaces/dots when creating directories, so a stem
    # like "foo " would compute a path that mkdir() creates as "foo" but later os.scandir()
    # calls on the un-stripped "foo " path fail with FileNotFoundError. Strip to match reality.
    out_dir = out_root / video_path.stem.strip()
    if out_dir.exists() and any(out_dir.iterdir()) and not overwrite:
        print(f"[skip] {video_path.name} keyframes already exist in {out_dir}")
        return True
    out_dir.mkdir(parents=True, exist_ok=True)

    if overwrite:
        # Stale PNGs from an earlier run would block the timestamp rename below,
        # leaving un-suffixed orphans behind.
        for old_png in out_dir.glob("*.png"):
            old_png.unlink()

    # eq(n,0) must come first: prev_selected_t is NaN until something is selected, so
    # "t - prev_selected_t >= interval" is false forever on a lecture whose scene score
    # never clears the threshold. Without this seed those videos yield zero frames while
    # ffmpeg still exits 0. Selecting frame 0 bootstraps the periodic floor.
    select = f"eq(n,0)+gt(scene,{threshold})"
    if select_interval > 0:
        select += f"+gte(t-prev_selected_t,{select_interval})"

    cmd = [
        "ffmpeg", "-y" if overwrite else "-n",
        "-i", str(video_path),
        "-vf", f"select='{select}',showinfo",
        "-fps_mode", "vfr",
        str(out_dir / "%04d.png"),
    ]
    print(f"[run] {video_path.name} -> {out_dir}/")
    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode != 0:
        print(f"[error] ffmpeg failed for {video_path.name}:\n{result.stderr}", file=sys.stderr)
        return False

    # Must run before dedup: the rename pairs PNGs to timestamps by position, so
    # deleting a frame first would shift every later frame onto the wrong timestamp.
    rename_with_timestamps(out_dir, result.stderr)

    if dedup:
        total = len(list(out_dir.glob("*.png")))
        removed = dedup_frames(out_dir, dedup_threshold)
        print(f"[dedup] {video_path.name}: kept {total - removed} of {total} (removed {removed})")
    return True


def main():
    parser = argparse.ArgumentParser(
        description="Extract keyframes from video(s) via ffmpeg: scene changes plus a periodic "
                    "floor, with near-identical frames dropped afterwards. Output filenames are "
                    "tagged with the frame's timestamp (e.g. 0007_t02-15.png)."
    )
    parser.add_argument("input", type=Path, help="Video file, or directory to scan recursively for videos")
    parser.add_argument("-o", "--output-dir", type=Path, default=Path("slides"),
                         help="Output root directory (default: ./slides). "
                              "Each video gets its own subfolder named after its stem.")
    parser.add_argument("--threshold", type=float, default=0.3,
                         help="Scene-change sensitivity threshold, 0-1 (default: 0.3)")
    parser.add_argument("--select-interval", type=float, default=60.0,
                         help="Also grab a frame whenever this many seconds have passed since the "
                              "last one, so gradual on-screen changes are not missed. "
                              "0 disables, leaving pure scene detection (default: 60)")
    parser.add_argument("--no-dedup", dest="dedup", action="store_false",
                         help="Keep near-identical frames instead of dropping them")
    parser.add_argument("--dedup-threshold", type=float, default=0.0008,
                         help="Fraction of the frame that must change for it to count as a new "
                              "frame (default: 0.0008)")
    parser.add_argument("--overwrite", action="store_true", help="Re-extract even if keyframes already exist")
    args = parser.parse_args()

    videos = collect_videos(args.input)
    if not videos:
        print(f"No video files found under {args.input}", file=sys.stderr)
        sys.exit(1)

    ok = fail = 0
    for video in videos:
        if extract_one(video, args.output_dir, args.threshold, args.overwrite,
                        args.select_interval, args.dedup, args.dedup_threshold):
            ok += 1
        else:
            fail += 1

    print(f"Done. {ok} succeeded, {fail} failed.")
    if fail:
        sys.exit(1)


if __name__ == "__main__":
    main()
