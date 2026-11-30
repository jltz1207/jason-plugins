---
name: md-to-html
description: Convert a Markdown note (or a folder of notes) into a standalone, nicely styled HTML file that renders mermaid diagrams, Obsidian callouts (> [!note] / [!warning]), <details>, code highlighting, base64 images and a table of contents, with light/dark theme. Use when the user runs /md-to-html or asks to turn / export / render a .md note as HTML or a web page.
argument-hint: "<file.md | folder> [--out <dir>] [--open]"
---

# md-to-html

Convert Markdown notes into standalone HTML pages using the bundled script
`scripts/md_to_html.py` (Python stdlib only, no `pip install` needed).

## How it works

- The script embeds the raw Markdown inside the HTML; the page renders it in
  the browser with `marked` (Markdown), `mermaid` (diagrams) and
  `highlight.js` (code), loaded from pinned CDN versions.
  - Viewing therefore needs internet access the first time (CDN); the file
    itself is a single self-contained `.html`.
- YAML frontmatter is stripped from the body and shown as a small meta block
  (`tags`, `created`, `aliases`, ...).
- Obsidian callouts `> [!note]`, `> [!warning]`, `> [!tip]` ... become
  coloured boxes; `> [!note]- title` (collapsible) becomes `<details>`.
- ` ```mermaid ` blocks are rendered as diagrams; render errors are shown
  inline in red instead of silently disappearing.
- Relative links to other `.md` files are rewritten to `.html` so a converted
  folder still links together (anchors are kept).
- A table of contents is built from `##` / `###` headings (sidebar on wide
  screens, top on narrow ones).

## Steps

1. Resolve the target from the arguments: a single `.md` file or a folder.
   If none was given, ask which note (or use the file the user is clearly
   talking about).
2. Decide the output location:
   - `--out <dir>` if the user gave one.
   - Otherwise default to the scratchpad directory (or ask) when the source is
     inside a git repo / notes vault — do not litter the vault with `.html`
     files unless the user asks for them to sit next to the notes.
3. Run:

   ```bash
   python "${CLAUDE_PLUGIN_ROOT}/skills/md-to-html/scripts/md_to_html.py" <target> --out <dir>
   ```

   - Folder input converts every `*.md` recursively, keeping the relative
     folder structure under `--out`.
   - Add `--open` to open the result in the default browser.
4. Report the output path(s). For a single file, offer to open it in the
   browser pane (`mcp__Claude_Browser__preview_start` with a `file:///` URL)
   or send it with `SendUserFile` (`display: "render"`).
5. If the user wants it hosted / shared, publish the generated HTML with the
   Artifact tool instead of hand-writing a new page.

## Options

| Flag | Meaning |
|---|---|
| `--out DIR` | Output directory (default: next to each source file) |
| `--open` | Open the (first) generated file in the default browser |
| `--no-toc` | Skip the table of contents |
| `--title TEXT` | Override the page title (single-file mode) |
