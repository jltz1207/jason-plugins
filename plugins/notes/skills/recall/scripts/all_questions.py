"""Render every question in use on one page, as HTML and as Markdown.

The pages are snapshots. `recall.py serve` renders the HTML one from the current state instead,
and only then can it save answers and results.
"""

import html

from issue_html import article, build
from issue_md import entry

SHELVES = {"new": "新題", "review": "複習", "done": "已完成"}
MEANING = "新題：還沒做過。複習：已到期，或上次要先看答案。已完成：做過而且未到期，或已畢業。"

# Hides what the two lists do not select. Questions stay in place after a click; reloading sorts them again.
FILTER = """
const picks = [...document.querySelectorAll("#filter select")];
const filter = () => {
  const [shelf, topic] = picks.map(p => p.value);
  for (const group of document.querySelectorAll("[data-topic]")) {
    group.hidden = topic !== "" && group.dataset.topic !== topic;
  }
  for (const part of document.querySelectorAll("[data-shelf]")) {
    part.hidden = (shelf !== "" && part.dataset.shelf !== shelf) || !part.querySelector("[data-topic]:not([hidden])");
  }
};
for (const p of picks) p.addEventListener("change", filter);
filter();
"""


def select(label, names):
    """`names` maps a value to its text."""
    options = "".join(f'<option value="{html.escape(v)}">{html.escape(t)}</option>' for v, t in names.items())
    return f'<label>{label} <select autocomplete="off"><option value="">全部</option>{options}</select></label>'


def standing(question, shelf, blocked):
    """Where the question is now, shown beside its buttons."""
    if blocked:
        return "待核對：筆記有更新，核對後才可以記錄"
    if question["status"] == "graduated":
        return "已畢業"
    if shelf == "new":
        return ""
    if shelf == "done":
        return f"下次 {question['due']}"
    return f"到期日 {question['due']}"


def all_page(day, shelves, blocked=(), results=None, answers=None, answer_day=None, issue_link=None):
    """`shelves` maps the names in SHELVES to {topic: questions}; `answer_day` gives the date a
    question's answer is saved under; `issue_link` is the address of the weekly issue."""
    items, topics, number = [], {}, 0
    for shelf, groups in shelves.items():
        if not groups:
            continue
        total = sum(map(len, groups.values()))
        items.append(f'<section data-shelf="{shelf}">\n<h2>{SHELVES[shelf]} <span>{total} 題</span></h2>')
        for topic, questions in groups.items():
            topics[topic] = topic
            items.append(f'<section data-topic="{html.escape(topic)}">')
            items.append(f'<h3 class="topic">{html.escape(topic)} <span>{len(questions)} 題</span></h3>')
            for q in questions:
                number += 1
                stopped = q["id"] in blocked
                items.append(
                    article(
                        number,
                        q,
                        answer_day(q) if answer_day else day,
                        (results or {}).get(q["id"]),
                        (answers or {}).get(q["id"], {}),
                        standing(q, shelf, stopped),
                        level=4,
                        recordable=not stopped,
                    )
                )
            items.append("</section>")
        items.append("</section>")
    intro = (
        f"共 {number} 題。{MEANING}"
        "先憑記憶作答，再展開答案核對，然後按「想得起來」或「先看了答案」；按一題就記錄一題，不用全部做完。"
        "未到期的題目按「想得起來」不會改變下次日期。重新載入頁面會重新分類。"
    )
    controls = (
        f'<div id="filter">{select("分類", {s: SHELVES[s] for s, g in shelves.items() if g})}'
        f'{select("主題", dict(sorted(topics.items())))}</div>'
    )
    return build(
        title=f"全部題目 {day}",
        day=day,
        intro=intro,
        items=controls + "\n" + "\n".join(items),
        link=(issue_link, "本期週刊") if issue_link else None,
        api="/all",
        script=FILTER,
    )


def all_markdown(day, shelves, blocked=()):
    lines = [
        f"# 全部題目 {day}",
        "",
        "由 script 產生，不要手動改；下次執行 `/notes:recall` 會換成新的一份。這一頁只供閱讀，用 `_review/open.cmd` 開啟網頁版才可以記錄。",
        "",
        "| 分類 | 題數 | 意思 |",
        "|---|---|---|",
    ]
    for shelf, meaning in zip(SHELVES, MEANING.rstrip("。").split("。")):
        lines.append(f"| {SHELVES[shelf]} | {sum(map(len, shelves[shelf].values()))} | {meaning.split('：', 1)[1]} |")
    number = 0
    for shelf, groups in shelves.items():
        if groups:
            lines += ["", "---", f"## {SHELVES[shelf]}（{sum(map(len, groups.values()))} 題）"]
        for place, (topic, questions) in enumerate(groups.items()):
            lines += ["", *(["---"] if place else []), f"### {topic}（{len(questions)} 題）"]
            for q in questions:
                number += 1
                lines += ["", *entry(number, q, level=4)]
                if note := standing(q, shelf, q["id"] in blocked):
                    lines += ["", f"*{note}*"]
    return "\n".join(lines) + "\n"
