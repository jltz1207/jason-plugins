"""Render the progress pages: one per calendar month, plus an overview.

A note belongs to the month of its frontmatter `created` date, and a question to the month of its note.
The pages never contain answers.
"""

import calendar
import re

from attempts import kind

UNDATED = "undated"
PROGRESS = ("還沒做", "不熟", "複習中", "畢業")


def note_month(path):
    """Return 'YYYY-MM' from the frontmatter `created` field, or 'undated'."""
    with open(path, encoding="utf-8-sig", errors="replace") as file:
        head = file.read(3000)
    frontmatter = re.match(r"---\n(.*?)\n---", head, re.S)
    created = frontmatter and re.search(r"^created:\s*[\"']?(\d{4}-(?:0[1-9]|1[0-2]))-\d\d", frontmatter[1], re.M)
    return created[1] if created else UNDATED


def month_range(month):
    year, number = map(int, month.split("-"))
    return f"01/{number:02d}/{year} – {calendar.monthrange(year, number)[1]}/{number:02d}/{year}"


def cell(text):
    return " ".join(text.split("\n```")[0].split()).replace("|", "\\|")


def link(note):
    return f"[{note.rsplit('/', 1)[-1]}](../../{note.replace(' ', '%20')})"


def to_relearn(question):
    return kind(question, question["history"]) == "relearn"


def progress(questions):
    """The number of questions, then one number for each name in PROGRESS."""
    graduated = sum(q["status"] == "graduated" for q in questions)
    undone = sum(not q["history"] for q in questions)
    relearn = sum(map(to_relearn, questions))
    return len(questions), undone, relearn, len(questions) - undone - relearn - graduated, graduated


def month_page(month, notes, questions, skipped, name_of, limit, issued, paused, blocked):
    """`name_of` gives the topic name of a note; `paused` holds the ids whose topic is not selected; `blocked` holds the ids to check against the notes first; `skipped` maps a note to why it gets no question; `issued` holds the ids already published."""
    groups = {}
    for q in questions:
        groups.setdefault(name_of(q["note"]), []).append(q)
    ordered = sorted(groups.items(), key=lambda item: (-len(item[1]), item[0]))
    covered = {q["note"] for q in questions}
    waiting = [n for n in notes if n not in covered and n not in skipped]
    left_out = [n for n in notes if n not in covered and n in skipped]

    lines = [
        f"# 回想題目 {month}",
        "",
        f"範圍：{month_range(month)}，以筆記的 `created` 日期計算。由 script 產生，不要手動改。",
        "",
        f"- 筆記：{len(notes)} 篇（有題目 {len(covered)}、還沒有題目 {len(waiting)}、不出題 {len(left_out)}）",
        f"- 題目：{len(questions)} 題，每月上限 {limit} 題" + ("（已超過）" if len(questions) > limit else ""),
    ]
    if questions:
        lines += ["", "---", "## 進度", "", f"| 主題 | 題數 | {' | '.join(PROGRESS)} |", "|---|---|---|---|---|---|"]
        for name, group in ordered:
            lines.append(f"| {name} | " + " | ".join(map(str, progress(group))) + " |")
        lines.append("| **合計** | " + " | ".join(f"**{n}**" for n in progress(questions)) + " |")
        lines += ["", "---", "## 題目"]
        for index, (name, group) in enumerate(ordered):
            lines += ["", *(["---"] if index else []), f"### {name}", "", "| 題目 | 來源 | 做過 | 下次 |", "|---|---|---|---|"]
            for q in sorted(group, key=lambda q: (q["note"], q["id"])):
                if q["status"] == "graduated":
                    due = "畢業"
                elif q["id"] in paused:
                    due = "暫停"
                elif q["id"] in blocked:
                    due = "待核對"
                elif q["history"]:
                    due = q["due"] + ("（不熟）" if to_relearn(q) else "")
                else:
                    due = "已出題，還沒做" if q["id"] in issued else "等待出題"
                lines.append(f"| {cell(q['question'])} | {link(q['note'])} | {len(q['history'])} 次 | {due} |")
    if waiting:
        lines += ["", "---", "## 還沒有題目的筆記", "", "<details>", f"<summary>{len(waiting)} 篇</summary>", ""]
        lines += [f"- {name_of(n)}：{link(n)}" for n in waiting]
        lines += ["", "</details>"]
    if left_out:
        lines += ["", "---", "## 不出題的筆記", "", "<details>", f"<summary>{len(left_out)} 篇</summary>", ""]
        lines += ["| 主題 | 筆記 | 原因 |", "|---|---|---|"]
        lines += [f"| {name_of(n)} | {link(n)} | {cell(skipped[n])} |" for n in left_out]
        lines += ["", "</details>"]
    return "\n".join(lines) + "\n"


def overview_page(months, undated, limit):
    """`months` maps 'YYYY-MM' to (notes, questions)."""
    lines = [
        "# 每月回想進度",
        "",
        f"以筆記的 `created` 日期分月，每月上限 {limit} 題。由 script 產生，不要手動改。",
        "",
        "| 月份 | 筆記 | 題數 | 做過 | 不熟 | 畢業 |",
        "|---|---|---|---|---|---|",
    ]
    totals = [0, 0, 0, 0, 0]
    for month in sorted(months, reverse=True):
        notes, questions = months[month]
        total, undone, relearn, _, graduated = progress(questions)
        row = [len(notes), total, total - undone, relearn, graduated]
        totals = [a + b for a, b in zip(totals, row)]
        share = f"{row[2]}（{row[2] / total:.0%}）" if total else "–"
        lines.append(f"| [{month}]({month}.md) | {row[0]} | {row[1]} | {share} | {row[3]} | {row[4]} |")
    share = f"{totals[2]}（{totals[2] / totals[1]:.0%}）" if totals[1] else "–"
    lines.append(f"| **合計** | **{totals[0]}** | **{totals[1]}** | **{share}** | **{totals[3]}** | **{totals[4]}** |")
    lines += ["", "「做過」是至少記錄過一次的題目，包括已畢業的；「不熟」是最近一次要先看答案，或之後答案有更新的題目。"]
    if undated:
        lines += ["", f"另有 {undated} 篇筆記沒有 `created` 日期，不計入任何月份。"]
    return "\n".join(lines) + "\n"
