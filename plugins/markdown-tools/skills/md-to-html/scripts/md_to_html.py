#!/usr/bin/env python3
"""Convert Markdown notes to standalone HTML pages (client-side rendering).

Stdlib only. The Markdown is embedded as JSON and rendered in the browser by
marked + mermaid + highlight.js (pinned CDN versions).
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import webbrowser
from pathlib import Path

MARKED = "https://cdn.jsdelivr.net/npm/marked@12.0.2/marked.min.js"
MERMAID = "https://cdn.jsdelivr.net/npm/mermaid@10.9.1/dist/mermaid.min.js"
HLJS = "https://cdnjs.cloudflare.com/ajax/libs/highlight.js/11.9.0/highlight.min.js"
HLJS_LIGHT = "https://cdnjs.cloudflare.com/ajax/libs/highlight.js/11.9.0/styles/github.min.css"
HLJS_DARK = "https://cdnjs.cloudflare.com/ajax/libs/highlight.js/11.9.0/styles/github-dark.min.css"

FRONTMATTER_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n", re.S)


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    """Very small YAML subset: `key: value` and `key:` followed by `- item` lists."""
    m = FRONTMATTER_RE.match(text)
    if not m:
        return {}, text
    meta: dict[str, str] = {}
    key = None
    for line in m.group(1).splitlines():
        if re.match(r"^\s*-\s+", line) and key:
            item = re.sub(r"^\s*-\s+", "", line).strip().strip("\"'")
            meta[key] = (meta[key] + ", " if meta[key] else "") + item
        elif ":" in line and not line.startswith(" "):
            key, _, val = line.partition(":")
            key = key.strip()
            val = val.strip()
            if val.startswith("[") and val.endswith("]"):
                val = ", ".join(v.strip().strip("\"'") for v in val[1:-1].split(",") if v.strip())
            meta[key] = val.strip("\"'")
    return meta, text[m.end():]


def guess_title(meta: dict[str, str], body: str, path: Path) -> str:
    if meta.get("title"):
        return meta["title"]
    m = re.search(r"^#\s+(.+)$", body, re.M)
    return m.group(1).strip() if m else path.stem


TEMPLATE = """<!doctype html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<link rel="stylesheet" href="__HLJS_LIGHT__" media="(prefers-color-scheme: light)">
<link rel="stylesheet" href="__HLJS_DARK__" media="(prefers-color-scheme: dark)">
<style>
:root {
  --bg: #ffffff; --fg: #1f2328; --muted: #59636e; --border: #d1d9e0;
  --code-bg: #f6f8fa; --link: #0969da; --quote: #59636e;
  --note: #0969da; --tip: #1a7f37; --warning: #9a6700; --danger: #cf222e; --info: #8250df;
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: #0d1117; --fg: #e6edf3; --muted: #9198a1; --border: #3d444d;
    --code-bg: #161b22; --link: #4493f8; --quote: #9198a1;
    --note: #4493f8; --tip: #3fb950; --warning: #d29922; --danger: #f85149; --info: #ab7df8;
  }
}
* { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body {
  margin: 0; background: var(--bg); color: var(--fg);
  font: 16px/1.7 -apple-system, "Segoe UI", "Noto Sans TC", "Microsoft JhengHei", sans-serif;
}
.layout { display: flex; gap: 40px; max-width: 1240px; margin: 0 auto; padding: 32px 16px 80px; }
main { flex: 1; min-width: 0; max-width: 860px; }
nav.toc { width: 260px; flex-shrink: 0; position: sticky; top: 24px; align-self: flex-start;
  max-height: calc(100vh - 48px); overflow: auto; font-size: 14px; }
nav.toc .toc-title { font-weight: 600; color: var(--muted); margin-bottom: 8px; }
nav.toc a { display: block; color: var(--muted); text-decoration: none; padding: 2px 0; }
nav.toc a:hover { color: var(--link); }
nav.toc a.h3 { padding-left: 14px; font-size: 13px; }
@media (max-width: 1000px) {
  .layout { flex-direction: column-reverse; gap: 0; }
  nav.toc { position: static; width: auto; max-height: none; border: 1px solid var(--border);
    border-radius: 8px; padding: 12px 16px; margin-bottom: 24px; }
}
.meta { font-size: 13px; color: var(--muted); border: 1px solid var(--border); border-radius: 8px;
  padding: 8px 14px; margin-bottom: 24px; }
.meta b { color: var(--fg); font-weight: 600; }
h1, h2, h3, h4 { line-height: 1.3; margin: 1.6em 0 .6em; }
h1 { font-size: 2em; margin-top: 0; padding-bottom: .3em; border-bottom: 1px solid var(--border); }
h2 { font-size: 1.5em; padding-bottom: .3em; border-bottom: 1px solid var(--border); }
h3 { font-size: 1.2em; }
a { color: var(--link); }
hr { border: 0; border-top: 1px solid var(--border); margin: 2em 0; }
img { max-width: 100%; }
code { font-family: ui-monospace, "Cascadia Code", Consolas, monospace; font-size: .88em;
  background: var(--code-bg); padding: .15em .4em; border-radius: 4px; }
pre { background: var(--code-bg); border-radius: 8px; padding: 14px 16px; overflow-x: auto; line-height: 1.5; }
pre code { background: none; padding: 0; font-size: .86em; }
pre code.hljs { background: none; padding: 0; }
table { border-collapse: collapse; display: block; overflow-x: auto; margin: 1em 0; }
th, td { border: 1px solid var(--border); padding: 6px 12px; }
th { background: var(--code-bg); }
blockquote { margin: 1em 0; padding: 0 1em; color: var(--quote); border-left: 4px solid var(--border); }
blockquote > :first-child { margin-top: 0; } blockquote > :last-child { margin-bottom: 0; }
details { border: 1px solid var(--border); border-radius: 8px; padding: 8px 14px; margin: 1em 0; }
details > summary { cursor: pointer; font-weight: 600; }
.callout { border-left: 4px solid var(--c); border-radius: 6px; padding: 10px 16px; margin: 1em 0;
  background: color-mix(in srgb, var(--c) 9%, transparent); color: var(--fg); }
.callout-title { font-weight: 600; color: var(--c); margin-bottom: 4px; }
.callout > :last-child { margin-bottom: 0; }
details.callout > summary { color: var(--c); }
.mermaid { text-align: center; margin: 1.2em 0; overflow-x: auto; }
.mermaid-error { color: var(--danger); white-space: pre-wrap; font-size: 13px; }
</style>
</head>
<body>
<div class="layout">
  <main id="content"><noscript>This page needs JavaScript to render the Markdown.</noscript></main>
  __TOC__
</div>
<script id="md-data" type="application/json">__DATA__</script>
<script src="__MARKED__"></script>
<script src="__HLJS__"></script>
<script src="__MERMAID__"></script>
<script>
(function () {
  const data = JSON.parse(document.getElementById('md-data').textContent);
  const main = document.getElementById('content');

  // GitHub-style heading slugs (keeps CJK).
  const seen = {};
  function slug(t) {
    let s = t.trim().toLowerCase().replace(/[^\\p{L}\\p{N}\\s_-]/gu, '').replace(/\\s+/g, '-');
    if (seen[s] != null) { seen[s] += 1; s = s + '-' + seen[s]; } else { seen[s] = 0; }
    return s;
  }

  marked.use({ gfm: true, breaks: false });
  let out = marked.parse(data.body);

  // Meta block from frontmatter.
  const metaKeys = Object.keys(data.meta).filter(k => k !== 'title' && data.meta[k]);
  let metaHtml = '';
  if (metaKeys.length) {
    metaHtml = '<div class="meta">' + metaKeys.map(k =>
      '<b>' + esc(k) + '</b>: ' + esc(data.meta[k])).join(' &nbsp;·&nbsp; ') + '</div>';
  }
  main.innerHTML = metaHtml + out;

  function esc(s) { return String(s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c])); }

  // Obsidian callouts: > [!type] title   /   > [!type]- title (collapsible)
  const labels = { note: 'Note', tip: 'Tip', hint: 'Tip', important: 'Important', info: 'Info',
    warning: 'Warning', caution: 'Caution', danger: 'Danger', error: 'Error', bug: 'Bug',
    example: 'Example', quote: 'Quote', question: 'Question', success: 'Success', abstract: 'Summary', summary: 'Summary', todo: 'Todo' };
  const colors = { note: 'note', info: 'note', todo: 'note', abstract: 'info', summary: 'info', example: 'info', quote: 'info',
    tip: 'tip', hint: 'tip', success: 'tip', important: 'info', question: 'warning',
    warning: 'warning', caution: 'warning', danger: 'danger', error: 'danger', bug: 'danger' };
  main.querySelectorAll('blockquote').forEach(bq => {
    const p = bq.querySelector(':scope > p:first-child');
    if (!p) return;
    const m = p.innerHTML.match(/^\\s*\\[!(\\w+)\\]([+-]?)\\s*([^\\n<]*)(?:\\n|<br>)?/);
    if (!m) return;
    const type = m[1].toLowerCase();
    const title = m[3].trim() || labels[type] || m[1];
    p.innerHTML = p.innerHTML.slice(m[0].length);
    if (!p.innerHTML.trim()) p.remove();
    const box = document.createElement(m[2] ? 'details' : 'div');
    if (m[2] === '+') box.open = true;
    box.className = 'callout';
    box.style.setProperty('--c', 'var(--' + (colors[type] || 'note') + ')');
    const head = document.createElement(m[2] ? 'summary' : 'div');
    head.className = 'callout-title';
    head.innerHTML = title;
    box.appendChild(head);
    while (bq.firstChild) box.appendChild(bq.firstChild);
    bq.replaceWith(box);
  });

  // Mermaid blocks -> div.mermaid ; other code -> highlight.js
  main.querySelectorAll('pre > code').forEach(code => {
    if (code.classList.contains('language-mermaid')) {
      const div = document.createElement('div');
      div.className = 'mermaid';
      div.textContent = code.textContent;
      code.parentElement.replaceWith(div);
    } else if (window.hljs) {
      hljs.highlightElement(code);
    }
  });

  // Rewrite relative .md links to .html
  main.querySelectorAll('a[href]').forEach(a => {
    const h = a.getAttribute('href');
    if (/^[a-z]+:|^#|^\\/\\//i.test(h)) return;
    a.setAttribute('href', h.replace(/\\.md(#|$)/i, '.html$1'));
  });

  // Heading ids + TOC
  const toc = document.getElementById('toc-list');
  main.querySelectorAll('h1, h2, h3, h4').forEach(h => {
    if (!h.id) h.id = slug(h.textContent);
    if (toc && (h.tagName === 'H2' || h.tagName === 'H3')) {
      const a = document.createElement('a');
      a.href = '#' + h.id; a.textContent = h.textContent; a.className = h.tagName.toLowerCase();
      toc.appendChild(a);
    }
  });
  if (location.hash) { const t = document.getElementById(decodeURIComponent(location.hash.slice(1))); if (t) t.scrollIntoView(); }

  if (window.mermaid) {
    const dark = window.matchMedia('(prefers-color-scheme: dark)').matches;
    mermaid.initialize({ startOnLoad: false, theme: dark ? 'dark' : 'default', securityLevel: 'loose' });
    const nodes = Array.from(main.querySelectorAll('.mermaid'));
    (async () => {
      for (let i = 0; i < nodes.length; i++) {
        const el = nodes[i], src = el.textContent;
        try {
          const { svg } = await mermaid.render('mmd-' + i, src);
          el.innerHTML = svg;
        } catch (e) {
          el.innerHTML = '<div class="mermaid-error">Mermaid error: ' + esc(e.message || e) + '</div><pre><code>' + esc(src) + '</code></pre>';
          const stray = document.getElementById('dmmd-' + i); if (stray) stray.remove();
        }
      }
    })();
  }
})();
</script>
</body>
</html>
"""

TOC_HTML = '<nav class="toc"><div class="toc-title">目錄</div><div id="toc-list"></div></nav>'


def convert(src: Path, dst: Path, toc: bool = True, title: str | None = None) -> Path:
    text = src.read_text(encoding="utf-8-sig")
    meta, body = parse_frontmatter(text)
    page_title = title or guess_title(meta, body, src)
    data = json.dumps({"meta": meta, "body": body}, ensure_ascii=False)
    # Prevent `</script>` / `<!--` inside the note from breaking the JSON script tag.
    data = data.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    out = (
        TEMPLATE.replace("__TITLE__", html.escape(page_title))
        .replace("__HLJS_LIGHT__", HLJS_LIGHT)
        .replace("__HLJS_DARK__", HLJS_DARK)
        .replace("__MARKED__", MARKED)
        .replace("__MERMAID__", MERMAID)
        .replace("__HLJS__", HLJS)
        .replace("__TOC__", TOC_HTML if toc else "")
        .replace("__DATA__", data)
    )
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(out, encoding="utf-8")
    return dst


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("target", type=Path, help=".md file or folder")
    ap.add_argument("--out", type=Path, help="output directory (default: next to source)")
    ap.add_argument("--open", action="store_true", help="open the first result in a browser")
    ap.add_argument("--no-toc", action="store_true", help="omit the table of contents")
    ap.add_argument("--title", help="override page title (single file only)")
    args = ap.parse_args()

    target = args.target.resolve()
    if not target.exists():
        print(f"error: {target} not found", file=sys.stderr)
        return 1

    if target.is_file():
        pairs = [(target, (args.out.resolve() if args.out else target.parent) / (target.stem + ".html"))]
    else:
        skip = {".git", "node_modules", ".obsidian", ".claude"}
        files = [p for p in sorted(target.rglob("*.md")) if not skip & set(p.relative_to(target).parts)]
        base = args.out.resolve() if args.out else target
        pairs = [(p, base / p.relative_to(target).with_suffix(".html")) for p in files]

    results = []
    for src, dst in pairs:
        results.append(convert(src, dst, toc=not args.no_toc, title=args.title if len(pairs) == 1 else None))
        print(dst)
    print(f"converted {len(results)} file(s)", file=sys.stderr)

    if args.open and results:
        webbrowser.open(results[0].as_uri())
    return 0


if __name__ == "__main__":
    sys.exit(main())
