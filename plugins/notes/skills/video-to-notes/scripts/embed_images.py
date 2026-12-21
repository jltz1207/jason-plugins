"""Embed slide images into a note as base64, keeping the payload out of the prose.

Obsidian wikilinks like ![[slides/{stem}/0002_t04-30.png]] only resolve when the
image lives inside the vault. Notes in notes_draft/ reference slides/ outside the
vault, so the images never render. This script rewrites every such wikilink into a
self-contained base64 image, so the note displays correctly anywhere (Obsidian,
GitHub preview, any markdown viewer).

The data goes in as a markdown *reference* link: the body keeps a one-line
`![0002_t04-30][0002_t04-30]` and every payload is collected at the end of the file
as `[0002_t04-30]: data:image/jpeg;base64,...`. A 200 KB base64 blob sitting inline
makes the surrounding prose impossible to read or edit; at the end it stays out of
the way while rendering identically.

Images are downscaled and re-encoded as JPEG first: the raw PNG keyframes are
~0.5-1 MB each, which would bloat the note past what an editor can handle.

Usage:
    python scripts/embed_images.py "notes_draft/<stem>.md"
    python scripts/embed_images.py "notes_draft/<stem>.md" --width 1280 --quality 80

Safe to re-run: images already in reference form are left alone, and any older
inline `![alt](data:...)` payload is relocated to the end without re-encoding.
"""

import argparse
import base64
import io
import re
import sys
from pathlib import Path

from PIL import Image

# Paths contain CJK characters; the default Windows console codepage cannot encode them.
for stream in (sys.stdout, sys.stderr):
    stream.reconfigure(encoding="utf-8", errors="replace")

WIKILINK = re.compile(r"!\[\[(?P<path>[^\]]+?\.(?:png|jpg|jpeg))\]\]", re.IGNORECASE)
INLINE = re.compile(r"!\[(?P<alt>[^\]]*)\]\((?P<uri>data:image/[a-z]+;base64,[A-Za-z0-9+/=]+)\)")
REF_DEF = re.compile(r"^\[(?P<label>[^\]]+)\]:\s*data:image/", re.MULTILINE)


def encode(image_path: Path, width: int, quality: int) -> tuple[str, int]:
    """Return (base64 data URI, encoded byte size) for one image."""
    img = Image.open(image_path).convert("RGB")
    if img.width > width:
        height = round(img.height * width / img.width)
        img = img.resize((width, height), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=quality, optimize=True, progressive=True)
    data = buf.getvalue()
    return "data:image/jpeg;base64," + base64.b64encode(data).decode("ascii"), len(data)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                      formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("note", help="path to the note markdown file")
    parser.add_argument("--work-dir", default=".", help="root that wikilink paths resolve against")
    parser.add_argument("--width", type=int, default=1280, help="max image width in px")
    parser.add_argument("--quality", type=int, default=80, help="JPEG quality (1-95)")
    args = parser.parse_args()

    note_path = Path(args.note)
    work_dir = Path(args.work_dir)
    text = note_path.read_text(encoding="utf-8")

    # Labels already defined at the end of the note, including any the user added by
    # hand. Their definitions stay exactly where they are and are never rewritten.
    existing = set(REF_DEF.findall(text))
    definitions: list[tuple[str, str]] = []
    missing: list[str] = []
    encoded_bytes = 0

    assigned: dict[str, str] = {}  # image name -> label actually used

    def label_for(name: str) -> str:
        """Pick a label for this image, avoiding any already defined in the note."""
        if name in assigned:
            return assigned[name]
        label = name
        suffix = 2
        while label in existing:
            label = f"{name}-{suffix}"
            suffix += 1
        existing.add(label)
        assigned[name] = label
        return label

    def add_wikilink(match: re.Match) -> str:
        nonlocal encoded_bytes
        rel = match.group("path")
        image_path = work_dir / rel
        if not image_path.is_file():
            missing.append(rel)
            return match.group(0)
        name = Path(rel).stem
        known = name in assigned
        label = label_for(name)
        # The same image used twice needs only one definition; markdown allows a
        # label to be referenced any number of times.
        if not known:
            uri, size = encode(image_path, args.width, args.quality)
            definitions.append((label, uri))
            encoded_bytes += size
            print(f"  {rel} -> {size / 1024:.0f} KB")
        return f"![{name}][{label}]"

    def relocate_inline(match: re.Match) -> str:
        name = match.group("alt") or f"image-{len(definitions) + 1}"
        known = name in assigned
        label = label_for(name)
        if not known:
            definitions.append((label, match.group("uri")))
            print(f"  moved inline payload to end: {name}")
        return f"![{name}][{label}]"

    text, wiki_count = WIKILINK.subn(add_wikilink, text)
    text, inline_count = INLINE.subn(relocate_inline, text)

    if missing:
        for rel in missing:
            print(f"ERROR: image not found: {rel}", file=sys.stderr)
        return 1
    if not definitions:
        print("No images to embed or relocate. Nothing to do.")
        return 0

    block = "\n".join(f"[{label}]: {uri}" for label, uri in definitions)
    text = text.rstrip("\n") + "\n\n" + block + "\n"
    note_path.write_text(text, encoding="utf-8")

    if wiki_count:
        print(f"Embedded {wiki_count} image(s), {encoded_bytes / 1024 / 1024:.2f} MB of JPEG data.")
    if inline_count:
        print(f"Relocated {inline_count} inline payload(s) to the end of the note.")
    longest = max(len(line) for line in text.split("\n") if not line.startswith("["))
    print(f"Note size: {len(text.encode('utf-8')) / 1024 / 1024:.2f} MB, "
          f"longest prose line: {longest} chars")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
