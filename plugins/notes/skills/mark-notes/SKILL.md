---
name: mark-notes
description: Add what was learned in the current conversation (or a given text / file) to Jason's notes vault (jason-notes, ~/Documents/Jason-storage/notes), after interviewing the user to confirm what to add and exactly where — extend an existing note's section or create a new note in the right topic folder. Follows the vault's own CLAUDE.md rules, runs demos so output is measured, updates the folder README index, then commits only the files it changed (never pushes). Use when the user runs /mark-notes, or says "加到筆記", "記到 notes", "把這個寫進 notes", "add this to my notes", "save this to the notes vault".
argument-hint: "[topic text | pasted snippet | file path]"
---

# /mark-notes

Add knowledge to the notes vault. The two things that must be confirmed with the user, never guessed:

1. **What** to add (the context).
2. **Where** to put it (an existing note's section, or a new file in which folder).

Reply to the user in Traditional Chinese. Ask with `AskUserQuestion` when it is available; otherwise ask the same questions in one short message and wait.

## Step 1 — Find the vault

- Default: `~/Documents/Jason-storage/notes` (case-insensitive on Windows, e.g. `C:\Users\user\Documents\jason-storage\notes`).
- Check that it exists and has a `CLAUDE.md` at its root. If not, ask the user where the vault clone is. Do not search the disk and do not guess.
- Ignore `.claude/worktrees/` inside the vault in every search below: those are other sessions' copies.

## Step 2 — Settle what to add

`$ARGUMENTS` is the context. Handle the three cases:

| `$ARGUMENTS` | Do |
|---|---|
| A file path | Normalise it (strip quotes, doubled slashes), read the whole file. Ask which parts to add if it covers more than one topic. |
| Free text (a topic or a pasted snippet) | Use it, plus whatever in the current conversation explains it. |
| Empty or vague ("this", "the above") | **Interview.** List 2–4 candidate topics from the current conversation (concrete: "`asyncio.Event`：set / clear / wait", not "asyncio"), `multiSelect: true`, and ask which to add. |

- Each candidate names the concept, not the project: the vault is a general knowledge base. A project (e.g. AsistAI) may appear only as the running example.
- If the answers contradict each other (e.g. a location chosen for a topic that was not selected), do not pick one silently: ask again, or follow the content answer and say so in the report.

## Step 3 — Load the vault rules

Read the vault's `CLAUDE.md` in full before searching or writing. It wins over any general note-writing rule (for example, it forbids a Self-Test section in new notes). Also read the `README.md` and `progress.md` of any folder you are about to touch.

## Step 4 — Find candidate locations

Search before asking, so the question offers real choices:

- `grep -ril` the key terms (API names, concepts, aliases) across the vault, excluding `.claude/`.
- Read the topic folders' `README.md` indexes to see where similar notes live.
- Check `progress.md` files for a **planned** item matching the topic (e.g. a row marked ⬜) — that is a strong candidate.
- For each matching note, read its headings (`grep -n "^#"`) and the section that overlaps, so you know whether the content is already there.

Then classify each candidate:

- **Already covered** → tell the user; offer only to add what is missing.
- **Extends a section** → which file, which section, as body text or as a supplementary blockquote.
- **New file** → which folder, which `NN-name.md` (next free number when the folder is numbered).

## Step 5 — Interview for the location

Ask one question with 2–4 options, recommendation first and marked `(Recommended)`. Each option names the exact target, e.g.:

- `Extend 03-asyncio-core/04-task-and-future.md Section 2` — as a supplementary blockquote under the existing callout
- `New file 04-asyncio-api/06-event.md` — fills progress.md item 21
- `New folder concurrency/07-patterns/`

The question must stand on its own (full vault path in the question text). If more than one topic was selected in Step 2, ask one location question per topic in the same `AskUserQuestion` call (at most 4).

## Step 6 — Verify before writing

- **Run every demo** in the session scratchpad (never inside the vault, never inside the user's repo), with `python -I`. Paste real output, trimmed to the relevant lines.
- Record the versions used (Python, packages) for the 查證 / 實測 label.
- Label every claim that is not measured: 推論 (say what it is inferred from), 引自官方文件，未實測, or 示意.
- Facts taken from a code repo: name the repo and file in the text. Do not link to files outside the vault: the vault is cloned on other machines where those paths do not exist.

## Step 7 — Write

Follow the vault `CLAUDE.md` exactly. The points most often missed:

- Extending a note: match that note's existing style and structure; do not reformat the rest of it. A side explanation goes in a `>` blockquote with a bold lead line; put `<br/>` above it when it is 3+ lines or follows another blockquote.
- New note: copy the frontmatter shape of its sibling notes; add a one-line entry to the folder's `README.md` index; if it fills a `progress.md` item, mark that item done.
- Cross-references in the form `<u>Section N.N</u>`; links as relative Markdown paths, checked to resolve.
- Mermaid: quote every CJK / punctuated label, use the note's own running example and real numbers.
- `---` above every heading, with the exceptions listed in the vault rules.

## Step 8 — Check and report

- Check every relative link you added resolves, and that `Section` references point at the right heading.
- Commit, every run, in the vault: `git add` **only the files this run created or changed** (never `git add -A`: other sessions may have uncommitted work there), then `git commit -m "notes: <what was added>"` in English, with no `Co-Authored-By` line. The user asked for this, so it overrides the vault rule "不要自動 commit" for this skill only. **Do not push.**
- If a file you changed already had uncommitted edits before this run, do not commit it; say so in the report.
- Report in Traditional Chinese: which file(s) changed and where (file + section), what was added in one line each, what was measured (with the version) and what is only 推論, and anything you skipped and why.
