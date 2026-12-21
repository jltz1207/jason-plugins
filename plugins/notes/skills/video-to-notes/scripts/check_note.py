#!/usr/bin/env python3
"""Mechanically check a finished note against the video-to-notes output rules.

The output rules (no timeline markers in the body, no self-test section, every
image inlined as base64, frontmatter complete) are easy to state and easy to
violate silently — a note with a stray `^t-04-30` anchor or an un-inlined
`![[...]]` wikilink looks perfectly fine until it is opened outside the vault.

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

# Obsidian block anchors: "^t-04-30" at the end of a line.
BLOCK_ANCHOR = re.compile(r"\^t-?\d{1,2}-\d{2}\s*$", re.MULTILINE)

# Prose that points at the video timeline instead of stating the content.
PROSE_TIMING = re.compile(
    r"(影片|視頻|video|片段|演講)\s*[約在]?\s*\d{1,2}:\d{2}"
    r"|\d{1,2}:\d{2}\s*(處|的時候|講到|提到|開始)"
    r"|(分鐘|秒)\s*(處|左右的地方|的地方)\s*(講|提|說)"
)

# Sections the note must not have. The speaker's own homework is allowed, so we
# only match headings that are clearly the note author quizzing the reader.
SELF_TEST = re.compile(
    r"^#{1,6}\s*(自我測驗|自我测验|小測驗|測驗題|練習題|复习题|複習題|"
    r"self[\s-]?test|quiz|review\s+questions|check\s+your\s+understanding)\s*$",
    re.MULTILINE | re.IGNORECASE,
)

# A wikilink image still awaiting embed_images.py.
WIKILINK_IMG = re.compile(r"!\[\[[^\]]+\.(?:png|jpg|jpeg)\]\]", re.IGNORECASE)

# A finished image: reference-style link, or an inline data URI.
REF_IMG = re.compile(r"!\[(?P<alt>[^\]]*)\]\[(?P<label>[^\]]+)\]")
INLINE_IMG = re.compile(r"!\[[^\]]*\]\((?P<uri>data:image/[a-z]+;base64,)")
REF_DEF = re.compile(r"^\[(?P<label>[^\]]+)\]:\s*data:image/", re.MULTILINE)

VERIFY = re.compile(r"\[VERIFY\]")

REQUIRED_FRONTMATTER = ("source_video", "duration", "created", "tags", "status")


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


def image_lines(note_path: Path, body: str) -> list[tuple[int, str]]:
    """Every finished-image reference in body order, as (line number, label)."""
    found = [(line_of(body, m.start()), m.group("label")) for m in REF_IMG.finditer(body)]
    for m in INLINE_IMG.finditer(body):
        found.append((line_of(body, m.start()), "<inline data URI>"))
    return sorted(found)


def has_explanation(body: str, line_no: int) -> bool:
    """True when a '>' blockquote appears before the next blank-line-separated break."""
    lines = body.split("\n")
    for line in lines[line_no:]:
        stripped = line.strip()
        if not stripped:
            continue
        return stripped.startswith(">")
    return False


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("note", type=Path, help="path to the finished note (.md)")
    parser.add_argument("--max-mb", type=float, default=2.5,
                        help="warn when the note exceeds this size in MB (default: 2.5)")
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

    # 2. No timeline markers leaked into the note.
    for match in BLOCK_ANCHOR.finditer(body):
        failures.append(f"line {line_of(body, match.start())}: block anchor "
                        f"'{match.group(0).strip()}' — headings carry no ^t-MM-SS anchor")

    for match in PROSE_TIMING.finditer(body):
        snippet = body.split("\n")[line_of(body, match.start()) - 1].strip()
        warnings.append(f"line {line_of(body, match.start())}: looks like a video-timeline "
                        f"reference — keep it only if the time is content: {snippet[:90]}")

    # 3. No self-test section.
    for match in SELF_TEST.finditer(body):
        failures.append(f"line {line_of(body, match.start())}: self-test heading "
                        f"'{match.group(0).strip()}' — quizzes are not part of the note")

    # 4. Every image inlined.
    for match in WIKILINK_IMG.finditer(body):
        failures.append(f"line {line_of(body, match.start())}: unresolved wikilink "
                        f"'{match.group(0)}' — run embed_images.py")

    definitions = set(REF_DEF.findall(text))
    images = image_lines(args.note, body)
    dangling = sorted({label for _, label in images if label not in definitions})
    for label in dangling:
        failures.append(f"image label '{label}' is referenced but never defined "
                        f"at the end of the file — run embed_images.py")

    # 5. Every image carries an explanation blockquote.
    for line_no, label in images:
        if not has_explanation(body, line_no):
            warnings.append(f"line {line_no}: image '{label}' has no '>' blockquote "
                            f"underneath explaining what it shows")

    # 6. Report.
    size_mb = len(text.encode("utf-8")) / 1024 / 1024
    if size_mb > args.max_mb:
        warnings.append(f"note is {size_mb:.2f} MB (over the {args.max_mb} MB budget) — "
                        f"probably too many embedded images")

    verify_hits = [line_of(body, m.start()) for m in VERIFY.finditer(body)]

    print(f"{args.note}")
    print(f"  size: {size_mb:.2f} MB   images: {len(images)}   [VERIFY]: {len(verify_hits)}")
    print(f"  sections: {len(re.findall(r'^## ', body, re.MULTILINE))}")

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
