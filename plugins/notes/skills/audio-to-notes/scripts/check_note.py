#!/usr/bin/env python3
"""Mechanically check a finished note against the audio-to-notes output rules.

The output rules (every section heading carries a real start time, no other
timeline markers, no self-test section, frontmatter complete) are easy to state
and easy to violate silently — a heading with a guessed "(47:10)" in a 40-minute
recording looks perfectly fine until someone tries to seek to it.

This script turns those rules into a check that either passes or names the exact
line. It is meant to be run between writing the note and reporting it.

    python check_note.py "C:/work/123.md"

Exit code 0 = no FAIL findings (warnings may still be printed).
Exit code 1 = at least one FAIL, or the file could not be read.

Note: a "timeline reference" warning is a prompt to look, not a verdict. Content
legitimately contains times ("2007–2008 年", "開盤後 30 分鐘"), so warnings print
the offending line and let the reader judge.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

# --- what we look for -------------------------------------------------------

# Section headings, and the "(MM:SS)" / "(H:MM:SS)" start time each must end with.
SECTION = re.compile(r"^## (?P<title>.+?)\s*$", re.MULTILINE)
HEADING_TIME = re.compile(r"\((?P<time>\d{1,2}:\d{2}(?::\d{2})?)\)$")
# A minutes field of 60+ means MM:SS was used past one hour ("(62:17)"); headings must
# use H:MM:SS there, as the transcript does.

# Obsidian block anchors: "^t-04-30" at the end of a line.
BLOCK_ANCHOR = re.compile(r"\^t-?\d{1,2}-\d{2}\s*$", re.MULTILINE)

# Prose that points at the recording timeline instead of stating the content.
PROSE_TIMING = re.compile(
    r"(錄音|音檔|影片|視頻|audio|recording|片段|演講)\s*[約在]?\s*\d{1,2}:\d{2}"
    r"|\d{1,2}:\d{2}\s*(處|的時候|講到|提到|開始)"
    r"|(分鐘|秒)\s*(處|左右的地方|的地方)\s*(講|提|說)"
)

# Sections the note must not have. The speaker's own homework is allowed, so we
# only match headings that are clearly the note author quizzing the reader.
SELF_TEST = re.compile(
    r"^#{1,6}\s*(自我測驗|自我测验|小測驗|測驗題|練習題|复习题|複習題|"
    r"self[\s-]?test|quiz|review\s+questions|check\s+your\s+understanding)"
    r"\s*(\((?:\d{1,2}:)?\d{1,2}:\d{2}\))?\s*$",
    re.MULTILINE | re.IGNORECASE,
)

# Audio notes carry no images; a wikilink image is a leftover from a template.
WIKILINK_IMG = re.compile(r"!\[\[[^\]]+\.(?:png|jpg|jpeg)\]\]", re.IGNORECASE)

VERIFY = re.compile(r"\[VERIFY\]")

DURATION = re.compile(r"^duration\s*:\s*[\"']?(?P<d>(?:\d{1,2}:)?\d{1,3}:\d{2})", re.MULTILINE)

REQUIRED_FRONTMATTER = ("source_audio", "duration", "created", "tags", "status")


def split_frontmatter(text: str) -> tuple[str, str]:
    """Return (frontmatter, body). Frontmatter is "" when absent."""
    if not text.startswith("---"):
        return "", text
    match = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n?", text, re.DOTALL)
    if not match:
        return "", text
    return match.group(1), text[match.end():]


def line_of(text: str, index: int) -> int:
    return text.count("\n", 0, index) + 1


def to_seconds(value: str) -> int:
    seconds = 0
    for part in value.split(":"):
        seconds = seconds * 60 + int(part)
    return seconds


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("note", type=Path, help="path to the finished note (.md)")
    args = parser.parse_args()

    if not args.note.is_file():
        print(f"ERROR: note not found: {args.note}", file=sys.stderr)
        return 1

    text = args.note.read_text(encoding="utf-8", errors="replace")
    front, body = split_frontmatter(text)
    failures: list[str] = []
    warnings: list[str] = []

    # 1. Frontmatter present and complete.
    if not front:
        failures.append("no YAML frontmatter (the file must open with a '---' block)")
    else:
        for key in REQUIRED_FRONTMATTER:
            if not re.search(rf"^{key}\s*:", front, re.MULTILINE):
                failures.append(f"frontmatter is missing '{key}:'")
    duration_match = DURATION.search(front)
    duration = to_seconds(duration_match.group("d")) if duration_match else None

    # 2. Every section heading carries a real start time, in order, inside the recording.
    sections = list(SECTION.finditer(body))
    previous: tuple[int, str] | None = None
    for match in sections:
        line_no = line_of(body, match.start())
        stamp = HEADING_TIME.search(match.group("title"))
        if not stamp:
            failures.append(f"line {line_no}: heading '## {match.group('title')}' has no "
                            f"'(MM:SS)' start time")
            continue
        parts = [int(p) for p in stamp.group("time").split(":")]
        if any(p >= 60 for p in parts[1:]):
            failures.append(f"line {line_no}: heading time ({stamp.group('time')}) has a "
                            f"seconds/minutes field of 60+")
            continue
        if len(parts) == 2 and parts[0] >= 60:
            failures.append(f"line {line_no}: heading time ({stamp.group('time')}) is past one "
                            f"hour — write it as H:MM:SS")
            continue
        seconds = to_seconds(stamp.group("time"))
        if duration is not None and seconds > duration:
            failures.append(f"line {line_no}: heading time ({stamp.group('time')}) is past the "
                            f"end of the recording — take it from a real transcript line")
        if previous and seconds < previous[0]:
            warnings.append(f"line {line_no}: heading time ({stamp.group('time')}) comes before "
                            f"the previous section's ({previous[1]}) — sections out of order?")
        previous = (seconds, stamp.group("time"))

    # 3. No other timeline markers leaked into the note.
    for match in BLOCK_ANCHOR.finditer(body):
        failures.append(f"line {line_of(body, match.start())}: block anchor "
                        f"'{match.group(0).strip()}' — use a '(MM:SS)' heading suffix instead")

    for match in PROSE_TIMING.finditer(body):
        snippet = body.split("\n")[line_of(body, match.start()) - 1].strip()
        warnings.append(f"line {line_of(body, match.start())}: looks like a timeline "
                        f"reference in body text — keep it only if the time is content: {snippet[:90]}")

    # 4. No self-test section.
    for match in SELF_TEST.finditer(body):
        failures.append(f"line {line_of(body, match.start())}: self-test heading "
                        f"'{match.group(0).strip()}' — quizzes are not part of the note")

    # 5. No leftover image embeds.
    for match in WIKILINK_IMG.finditer(body):
        failures.append(f"line {line_of(body, match.start())}: image wikilink "
                        f"'{match.group(0)}' — audio notes have no images")

    # 6. Report.
    verify_hits = [line_of(body, m.start()) for m in VERIFY.finditer(body)]
    duration_text = duration_match.group("d") if duration_match else "?"

    print(f"{args.note}")
    print(f"  sections: {len(sections)}   duration: {duration_text}   [VERIFY]: {len(verify_hits)}")

    if verify_hits:
        print(f"  [VERIFY] at line(s): {', '.join(str(n) for n in verify_hits)}")

    for warning in warnings:
        print(f"  WARN  {warning}")
    for failure in failures:
        print(f"  FAIL  {failure}")

    if failures:
        print(f"\n{len(failures)} failure(s). Fix before reporting the note.")
        return 1
    print(f"\nOK — {len(warnings)} warning(s), no failures.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
