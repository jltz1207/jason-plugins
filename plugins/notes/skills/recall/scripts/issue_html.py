"""Render recall questions as a standalone HTML page: the page frame, one question, and the weekly issue.

Saving answers and the result buttons need `recall.py serve`; opened as a file the page
keeps answers in that browser only.
"""

import html
import re

from attempts import before, outdated

SECTIONS = {"new": "新題", "review": "複習", "relearn": "上次不熟"}
RESULTS = {"recalled": "想得起來", "peeked": "先看了答案"}

PAGE = """<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
:root { color-scheme: light dark; --bg:#f7f7f5; --card:#fff; --text:#22252a; --muted:#646b75; --line:#dcdfe3; --accent:#1f6f5c; --code:#eef0f2; }
@media (prefers-color-scheme: dark) { :root { --bg:#17191c; --card:#202327; --text:#e6e8ea; --muted:#a0a7b0; --line:#363b41; --accent:#6cc7ae; --code:#2b2f35; } }
* { box-sizing: border-box; }
body { margin:0; background:var(--bg); color:var(--text); font:17px/1.75 "Microsoft JhengHei","PingFang TC","Noto Sans TC",system-ui,sans-serif; }
main { max-width:760px; margin:0 auto; padding:32px 16px 110px; }
h1 { font-size:1.6rem; margin:0 0 4px; }
.intro, .meta, .source { color:var(--muted); font-size:.9rem; }
article { background:var(--card); border:1px solid var(--line); border-radius:10px; padding:20px; margin:20px 0; }
h2 { font-size:1.2rem; margin:36px 0 0; }
h2 span, h3 span, h4 span { color:var(--muted); font-weight:normal; font-size:.9rem; }
article h3, article h4 { font-size:1rem; margin:0 0 8px; color:var(--accent); }
.topic { font-size:1.05rem; margin:28px 0 0; }
code { background:var(--code); border-radius:4px; padding:.1em .35em; font:.88em/1.5 Consolas,Menlo,monospace; overflow-wrap:anywhere; }
pre { background:var(--code); border-radius:8px; padding:12px; overflow-x:auto; }
pre code { padding:0; background:none; overflow-wrap:normal; }
textarea { width:100%; min-height:96px; padding:10px; font:inherit; font-size:16px; color:inherit; background:var(--bg); border:1px solid var(--line); border-radius:8px; resize:vertical; }
details { margin-top:12px; border-top:1px solid var(--line); padding-top:12px; }
summary { cursor:pointer; color:var(--accent); font-weight:600; }
.source { overflow-wrap:anywhere; }
.saved { min-height:1.5em; color:var(--muted); font-size:.85rem; }
.last { margin-top:12px; padding:8px 12px; border-left:3px solid var(--line); }
.last p { margin:0; white-space:pre-wrap; overflow-wrap:anywhere; }
footer { position:fixed; inset:auto 0 0; background:var(--card); border-top:1px solid var(--line); padding:10px 16px; display:flex; gap:16px; justify-content:center; align-items:center; }
.results { display:flex; flex-wrap:wrap; gap:10px; align-items:center; margin-top:14px; }
button { font:inherit; font-weight:600; padding:6px 18px; border:1px solid var(--accent); border-radius:8px; background:none; color:var(--accent); cursor:pointer; }
button[aria-pressed=true] { background:var(--accent); color:var(--card); }
button:disabled { opacity:.45; cursor:not-allowed; }
#filter { display:flex; flex-wrap:wrap; gap:12px 20px; margin:20px 0 0; }
select { font:inherit; font-size:16px; max-width:100%; padding:4px 8px; color:inherit; background:var(--card); border:1px solid var(--line); border-radius:8px; }
[hidden] { display:none !important; }
a { color:var(--accent); }
.next { color:var(--muted); font-size:.9rem; }
:focus-visible { outline:3px solid var(--accent); outline-offset:2px; }
</style>
</head>
<body>
<main>
<h1>__TITLE__</h1>
__LINK__<p class="intro">__INTRO__</p>
<p class="intro" id="offline" hidden><strong>這樣開啟不能記錄進度，答案也只會留在這個瀏覽器。</strong>請改用 <code>_review/open.cmd</code> 開啟。</p>
__ITEMS__
</main>
<footer><span id="count" role="status"></span></footer>
<script>
const boxes = [...document.querySelectorAll("textarea")];
const key = box => `recall-${box.dataset.day}-${box.dataset.id}`;
// Storage can be blocked (private mode, sandboxed preview); the page must still work.
const load = k => { try { return localStorage.getItem(k) || ""; } catch { return ""; } };
const save = (k, v) => { try { localStorage.setItem(k, v); } catch {} };
const forget = k => { try { localStorage.removeItem(k); } catch {} };
const served = location.protocol === "http:";
const post = (path, body, keepalive = false) => fetch("__API__" + path, {
  method: "POST",
  keepalive,
  headers: { "Content-Type": "application/json", "X-Recall": "1" },
  body: JSON.stringify({ issue: "__DAY__", ...body }),
});
const reason = error => error instanceof TypeError ? "連不到本機 server，請重新開啟 open.cmd" : error.message;
// The browser copy only holds text that answers.json does not have yet.
const stored = new Map(boxes.map(box => [box, box.value]));
const queue = new Map();
const timers = new Map();
const store = box => {
  clearTimeout(timers.get(box));
  // One request at a time per box, so that an older text never overwrites a newer one.
  const job = (queue.get(box) || Promise.resolve()).then(async () => {
    const text = box.value;
    if (text === stored.get(box)) return forget(key(box));
    const note = box.nextElementSibling;
    try {
      const response = await post("/answer", { id: box.dataset.id, day: box.dataset.day, text });
      if (!response.ok) throw new Error(await response.text());
      stored.set(box, text);
      if (box.value === text) { forget(key(box)); note.textContent = "答案已存檔"; }
    } catch (error) {
      note.textContent = `答案只暫存在這個瀏覽器：${reason(error)}`;
    }
  });
  queue.set(box, job);
  return job;
};
for (const box of boxes) {
  const pending = load(key(box));
  if (pending) box.value = pending;
  if (served && pending) store(box);
  box.addEventListener("input", () => {
    // An emptied box must reach the server too, so send it at once: storage cannot tell it from "nothing pending".
    save(key(box), box.value);
    if (!served) return;
    box.nextElementSibling.textContent = "";
    clearTimeout(timers.get(box));
    timers.set(box, setTimeout(store, box.value ? 800 : 0, box));
  });
  if (served) box.addEventListener("change", () => store(box));
}
if (served) addEventListener("pagehide", () => {
  for (const box of boxes) {
    if (box.value !== stored.get(box)) post("/answer", { id: box.dataset.id, day: box.dataset.day, text: box.value }, true).catch(() => {});
  }
});
const groups = [...document.querySelectorAll(".results")];
const chosen = group => group.querySelector("button[aria-pressed=true]");
const update = () => {
  const done = groups.map(chosen).filter(Boolean);
  const peeked = done.filter(b => b.dataset.result === "peeked").length;
  document.getElementById("count").textContent = ("__API__" ? `今天已記錄 ${done.length} 題` : `已完成 ${done.length} / ${groups.length}`) + (peeked ? `，不熟 ${peeked}` : "");
};
document.getElementById("offline").hidden = served;
for (const group of groups) {
  const buttons = [...group.querySelectorAll("button")];
  const next = group.querySelector(".next");
  for (const button of buttons) {
    button.disabled = !served;
    button.addEventListener("click", async () => {
      const result = button === chosen(group) ? null : button.dataset.result;
      for (const b of buttons) b.disabled = true;
      try {
        const response = await post("/read", { id: group.dataset.id, result });
        if (!response.ok) throw new Error(await response.text());
        const saved = await response.json();
        for (const b of buttons) b.setAttribute("aria-pressed", b.dataset.result === saved.result);
        next.textContent = saved.state;
      } catch (error) {
        next.textContent = `沒有記錄：${reason(error)}`;
      }
      for (const b of buttons) b.disabled = false;
      button.focus();
      update();
    });
  }
}
update();
__SCRIPT__</script>
</body>
</html>
"""


def inline(text):
    # Split on code spans first so ** inside code stays literal.
    parts = re.split(r"(`[^`]+`)", text)
    return "".join(
        f"<code>{html.escape(p[1:-1])}</code>"
        if len(p) > 2 and p[0] == p[-1] == "`"
        else re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", html.escape(p))
        for p in parts
    )


def render(text):
    """The Markdown subset the questions use: fences, bullets, paragraphs, `code`, **bold**."""
    out = []
    for i, block in enumerate(re.split(r"^```\w*\n(.*?)^```$", text, flags=re.M | re.S)):
        if i % 2:
            out.append(f"<pre><code>{html.escape(block)}</code></pre>")
            continue
        for part in re.split(r"\n\s*\n", block.strip()):
            lines = part.splitlines()
            if lines and all(line.startswith("- ") for line in lines):
                out.append("<ul>" + "".join(f"<li>{inline(l[2:])}</li>" for l in lines) + "</ul>")
            elif lines:
                out.append(f"<p>{'<br>'.join(inline(l) for l in lines)}</p>")
    return "\n".join(out)


def state_text(question, result):
    """When the question returns, shown beside the buttons once one is chosen."""
    if not result:
        return ""
    return "已畢業，不再出現" if question["status"] == "graduated" else f"下次 {question['due']}"


def article(number, q, day, result, mine, state="", level=3, recordable=True):
    """`mine` holds the user's answers to this question by date, and `day` the date of the one typed here.
    `state` is shown beside the buttons, which a question that is not `recordable` lacks."""
    last = max((d for d in mine if d < day), default=None)
    # Inside the folded part: seeing it first would turn recall into rereading.
    previous = (
        f'<div class="last"><strong>你上次的答案（{last}）</strong><p>{html.escape(mine[last])}</p></div>\n'
        if last
        else ""
    )
    buttons = "" if not recordable else "".join(
        f'<button type="button" data-result="{name}" aria-pressed="{str(name == result).lower()}">{label}</button>'
        for name, label in RESULTS.items()
    )
    updated = f" <span>內容已更新（{q['updated']['date']}）</span>" if outdated(q, before(q, day)) else ""
    return f"""<article>
<h{level}>{number}. {html.escape(q['type'])}{updated}</h{level}>
{render(q['question'])}
<textarea data-id="{q['id']}" data-day="{day}" aria-label="第 {number} 題的答案" placeholder="憑記憶寫下答案" autocomplete="off">
{html.escape(mine.get(day, ''))}</textarea>
<div class="saved" role="status"></div>
<details><summary>看答案</summary>
{render(q['answer'])}
{previous}<p class="source">來源：{html.escape(q['note'])}，{inline(q['section'])}</p>
</details>
<div class="results" data-id="{q['id']}">{buttons}<span class="next" role="status">{state}</span></div>
</article>"""


def build(title, day, intro, items, link=None, api="", script=""):
    """Fill the page frame. `link` is an (address, text) pair and `api` the path that saves this page's input."""
    page = PAGE.replace("__TITLE__", title).replace("__DAY__", day).replace("__API__", api).replace("__SCRIPT__", script)
    anchor = f'<p class="intro"><a href="{html.escape(link[0])}">{link[1]}</a></p>\n' if link else ""
    # The questions go in last, so that text inside them is never taken for a placeholder.
    return page.replace("__LINK__", anchor).replace("__INTRO__", intro).replace("__ITEMS__", items)


def issue_page(day, parts, results=None, answers=None, all_link=None):
    """`parts` maps the names in SECTIONS to questions; `results` maps an id to its result in this issue;
    `answers` is the content of answers.json; `all_link` is the address of the page with every question."""
    items = []
    number = 0
    for name, questions in parts.items():
        if questions:
            items.append(f"<h2>{SECTIONS[name]} <span>{len(questions)} 題</span></h2>")
        for q in questions:
            number += 1
            result = (results or {}).get(q["id"])
            mine = (answers or {}).get(q["id"], {})
            items.append(article(number, q, day, result, mine, state_text(q, result)))
    intro = (
        f"共 {number} 題。先憑記憶作答，再展開答案核對。不看答案也答得出，按「想得起來」；"
        "要看答案才懂，按「先看了答案」，很快會再出現。沒時間做的不用按，下期先出。按錯了，再按一次就取消。"
    )
    link = (all_link, "全部題目") if all_link else None
    return build(f"回想週刊 {day}", day, intro, "\n".join(items), link)
