"""Render one recall issue as a standalone HTML page.

Saving answers and the read buttons need `recall.py serve`; opened as a file the page
keeps answers in that browser only.
"""

import html
import re

PAGE = """<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>回想週刊 __DAY__</title>
<style>
:root { color-scheme: light dark; --bg:#f7f7f5; --card:#fff; --text:#22252a; --muted:#646b75; --line:#dcdfe3; --accent:#1f6f5c; --code:#eef0f2; }
@media (prefers-color-scheme: dark) { :root { --bg:#17191c; --card:#202327; --text:#e6e8ea; --muted:#a0a7b0; --line:#363b41; --accent:#6cc7ae; --code:#2b2f35; } }
* { box-sizing: border-box; }
body { margin:0; background:var(--bg); color:var(--text); font:17px/1.75 "Microsoft JhengHei","PingFang TC","Noto Sans TC",system-ui,sans-serif; }
main { max-width:760px; margin:0 auto; padding:32px 16px 110px; }
h1 { font-size:1.6rem; margin:0 0 4px; }
.intro, .meta, .source { color:var(--muted); font-size:.9rem; }
article { background:var(--card); border:1px solid var(--line); border-radius:10px; padding:20px; margin:20px 0; }
h2 { font-size:1rem; margin:0 0 8px; color:var(--accent); }
h2 span { color:var(--muted); font-weight:normal; }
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
button { font:inherit; font-weight:600; padding:6px 18px; border:0; border-radius:8px; background:var(--accent); color:var(--card); cursor:pointer; }
button.read { margin-top:12px; }
button.done { background:none; color:var(--accent); box-shadow:inset 0 0 0 1px var(--accent); }
button:disabled { opacity:.45; cursor:not-allowed; }
.next { margin-left:12px; color:var(--muted); font-size:.9rem; }
:focus-visible { outline:3px solid var(--accent); outline-offset:2px; }
</style>
</head>
<body>
<main>
<h1>回想週刊 __DAY__</h1>
<p class="intro">共 __COUNT__ 題。先憑記憶作答，再展開答案。按「已讀」會記錄次數並排下次日期；想不起來就先不要按，下期會再出現。</p>
<p class="intro" id="offline" hidden><strong>這樣開啟不能記錄已讀，答案也只會留在這個瀏覽器。</strong>請改用 <code>_review/open.cmd</code> 開啟。</p>
__ITEMS__
</main>
<footer><span id="count" role="status"></span></footer>
<script>
const boxes = [...document.querySelectorAll("textarea")];
const key = box => "recall-__DAY__-" + box.dataset.id;
// Storage can be blocked (private mode, sandboxed preview); the page must still work.
const load = k => { try { return localStorage.getItem(k) || ""; } catch { return ""; } };
const save = (k, v) => { try { localStorage.setItem(k, v); } catch {} };
const forget = k => { try { localStorage.removeItem(k); } catch {} };
const served = location.protocol === "http:";
const post = (path, body, keepalive = false) => fetch(path, {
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
      const response = await post("/answer", { id: box.dataset.id, text });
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
    if (box.value !== stored.get(box)) post("/answer", { id: box.dataset.id, text: box.value }, true).catch(() => {});
  }
});
const buttons = [...document.querySelectorAll("button.read")];
const update = () => {
  const done = buttons.filter(b => b.classList.contains("done")).length;
  document.getElementById("count").textContent = `已讀 ${done} / ${buttons.length}`;
};
const show = (button, read) => {
  button.classList.toggle("done", read);
  button.textContent = read ? "✓ 已讀（按一下取消）" : "已讀";
};
document.getElementById("offline").hidden = served;
for (const button of buttons) {
  button.disabled = !served;
  button.addEventListener("click", async () => {
    const read = !button.classList.contains("done");
    const next = button.nextElementSibling;
    button.disabled = true;
    try {
      const response = await post("/read", { id: button.dataset.id, read });
      if (!response.ok) throw new Error(await response.text());
      const result = await response.json();
      show(button, read);
      next.textContent = !read ? "" : result.status === "graduated" ? `第 ${result.count} 次，已畢業` : `第 ${result.count} 次，下次 ${result.due}`;
    } catch (error) {
      next.textContent = `沒有記錄：${reason(error)}`;
    }
    button.disabled = false;
    update();
  });
}
update();
</script>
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


def issue_page(day, questions, read=(), answers=None):
    """`read` holds the ids already marked as read in this issue; `answers` is the content of answers.json."""
    items = []
    for number, q in enumerate(questions, 1):
        done = q["id"] in read
        times = len(q["history"]) + (not done)
        label = f"第 {times} 次" if times > 1 else "新題"
        state = ""
        if done:
            state = f"第 {times} 次，" + ("已畢業" if q["status"] == "graduated" else f"下次 {q['due']}")
        mine = (answers or {}).get(q["id"], {})
        last = max((d for d in mine if d < day), default=None)
        # Inside the folded part: seeing it first would turn recall into rereading.
        before = (
            f'<div class="last"><strong>你上次的答案（{last}）</strong><p>{html.escape(mine[last])}</p></div>\n'
            if last
            else ""
        )
        items.append(
            f"""<article>
<h2>{number}. {html.escape(q['type'])} <span>{label}</span></h2>
{render(q['question'])}
<textarea data-id="{q['id']}" aria-label="第 {number} 題的答案" placeholder="憑記憶寫下答案" autocomplete="off">
{html.escape(mine.get(day, ''))}</textarea>
<div class="saved" role="status"></div>
<details><summary>看答案</summary>
{render(q['answer'])}
{before}<p class="source">來源：{html.escape(q['note'])}，{inline(q['section'])}</p>
</details>
<button class="read{' done' if done else ''}" type="button" data-id="{q['id']}">{'✓ 已讀（按一下取消）' if done else '已讀'}</button><span class="next" role="status">{state}</span>
</article>"""
        )
    page = PAGE.replace("__DAY__", day).replace("__COUNT__", str(len(questions)))
    return page.replace("__ITEMS__", "\n".join(items))
