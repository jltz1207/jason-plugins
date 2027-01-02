"""Read _review/topics.md, the checklist where the user selects which folders get questions.

The user owns every line. The script only appends folders it has never seen under 「未決定」.
"""

import re
from typing import NamedTuple

UNDECIDED = "## 未決定"
LINE = re.compile(r"- \[([ xX])\] (.+?) — `([^`]+)`")
TEMPLATE = f"""# 回想主題

打勾 `[x]` 的主題會出題，沒打勾的不會，已有的題目也會暫停。改完存檔就可以，下次執行 `recall.py` 時生效。

- 每行的格式：`- [x] 顯示名稱 — 資料夾`，資料夾要放在反引號裡。
- 想分細一點，就多加一行較深的資料夾，較深的那行優先。
- 新資料夾會自動加到「未決定」，打勾才會出題。

---
## 已決定

---
{UNDECIDED}
"""


class Topic(NamedTuple):
    name: str
    folder: str
    selected: bool
    decided: bool


class TopicError(Exception):
    pass


def parse(text, vault):
    topics, decided, fenced = {}, True, False
    for number, line in enumerate(text.splitlines(), 1):
        if line.startswith("```"):
            fenced = not fenced
        if fenced:
            continue
        if line.startswith("## "):
            decided = line.strip() != UNDECIDED
        if not re.match(r"\s*[-*+]\s*\[", line):
            continue
        match = LINE.fullmatch(line.strip())
        if not match:
            raise TopicError(f"topics.md line {number} is not '- [x] name — `folder`': {line.strip()}")
        mark, name, folder = match.groups()
        folder = folder.strip("/")
        if not (vault / folder).is_dir():
            raise TopicError(f"topics.md line {number}: folder not found: {folder}")
        if folder in topics:
            raise TopicError(f"topics.md line {number}: folder listed twice: {folder}")
        topics[folder] = Topic(name, folder, mark != " ", decided or mark != " ")
    return topics


def find(topics, note):
    """The topic with the deepest folder that holds the note, or None."""
    folder = note
    while "/" in folder:
        folder = folder.rsplit("/", 1)[0]
        if folder in topics:
            return topics[folder]
    return None


def new_folders(topics, notes):
    """Folders to offer for notes that no topic covers: the top folder, or one below it if that is split up."""
    found = set()
    for note in notes:
        parts = note.split("/")[:-1]
        if not parts or find(topics, note):
            continue
        if not any(folder.startswith(parts[0] + "/") for folder in topics):
            found.add(parts[0])
        elif len(parts) > 1:
            found.add("/".join(parts[:2]))
    return sorted(found)


def append_undecided(text, folders):
    lines = "".join(f"- [ ] {folder} — `{folder}`\n" for folder in folders)
    text = text.rstrip("\n") + "\n"
    if UNDECIDED not in text.splitlines():
        return f"{text}\n---\n{UNDECIDED}\n\n{lines}"
    before, after = text.split(UNDECIDED + "\n", 1)
    section, heading, rest = after.partition("\n---\n")
    return f"{before}{UNDECIDED}\n\n{(section.strip() + chr(10)).lstrip()}{lines}{heading}{rest}"
