"""Render questions as Markdown for reading on GitHub or in Obsidian, with the answers folded."""

import html
from pathlib import Path

from issue_html import SECTIONS


def entry(number, q, level=3):
    """One question. Pages that use it must lie two folders below the vault."""
    # Obsidian and GitHub both need %20 for spaces in a link target.
    target = "../../" + q["note"].replace(" ", "%20")
    return [
        f"{'#' * level} {number}. {q['type']}",
        "",
        q["question"],
        "",
        "<details>",
        "<summary>答案</summary>",
        "",
        q["answer"],
        "",
        f"來源：[{Path(q['note']).name}]({target})，{html.escape(q['section'], quote=False)}",
        "",
        "</details>",
        "",
        f"<!-- {q['id']} -->",
    ]


def issue_markdown(day, parts):
    lines = [
        f"# 回想週刊 {day}",
        "",
        f"共 {sum(map(len, parts.values()))} 題。先憑記憶寫下或說出答案，再展開對照；"
        "用 `_review/open.cmd` 開啟網頁版，按「想得起來」或「先看了答案」才會記錄進度。",
    ]
    number = 0
    for name, part in parts.items():
        if part:
            lines += ["", "---", f"## {SECTIONS[name]}（{len(part)} 題）"]
        for index, q in enumerate(part):
            number += 1
            lines += ["", *(["---"] if index else []), *entry(number, q)]
    return "\n".join(lines) + "\n"
