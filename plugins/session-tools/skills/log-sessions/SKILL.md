---
name: log-sessions
description: Write one daily log file per day with sessions (e.g. session-logs/<PC name>/20261212.md) recording what was done in every Claude Code session (CLI, desktop app, all projects), session by session, in a fixed Traditional Chinese template. First run covers the last 7 days including today; later runs fill the gap after the latest log up to today. Today's file is named with an "x" (20261218x.md) and is replaced on the next run. Use when the user runs /log-sessions or asks to log / record / journal their Claude sessions or daily work.
argument-hint: "[--days N] [--log-dir DIR]"
---

# /session-tools:log-sessions

Write daily session logs from the transcripts in `~/.claude/projects/*/*.jsonl` into the log folder
`~/Documents/Jason-storage/session-logs/<PC name>/` (e.g.
`C:\Users\jthlee\Documents\Jason-storage\session-logs\SKWOPC161\20261217.md`). Each PC only has its own
transcripts, so each PC writes to its own folder; the PC name comes from `COMPUTERNAME` (hostname elsewhere)
and is printed by `plan` as `pc`.

## File naming

- `YYYYMMDD.md`: a finished day.
- `YYYYMMDDx.md`: today. The day is not over, so the next run rewrites it and, once the date is past,
  replaces it with `YYYYMMDD.md` (the `x` file is deleted).

## Steps

1. Plan which dates to write (Python 3, stdlib only):
   ```
   python -I "${CLAUDE_PLUGIN_ROOT}/skills/log-sessions/scripts/collect_sessions.py" plan [--days N] [--log-dir DIR]
   ```
   It prints JSON with `dates` (each with its target `file` and `existing` files) and `delete`.
   - No log yet: the last `--days` days (default 7), today included, e.g. 2026-12-12 → 2026-12-18.
   - Latest log is an `x` file (e.g. `20261210x.md`): that day was not over when logged, so redo it:
     2026-12-10 … 2026-12-18.
   - Latest log is finished (e.g. `20261201.md`): that day is complete, so start the day after:
     2026-12-02 … 2026-12-18.
   - Today is always included.
   If the folder does not exist, create it. Tell the user the date range before writing.
2. For each date, collect that day's activity into the scratchpad:
   ```
   python -I "${CLAUDE_PLUGIN_ROOT}/skills/log-sessions/scripts/collect_sessions.py" collect YYYY-MM-DD > <scratchpad>/YYYYMMDD.txt
   ```
   Each session shows title, project (cwd), branch, session id, time span, ticket candidates
   (LOG/IT/SR numbers found in the cwd or messages) and every user prompt with Claude's final reply
   per turn, clipped to `--max-chars` (default 400). Slash-command prompts appear as
   `/skh:release-notes write notes for the patch`; built-in commands without arguments (`/export`) are
   dropped. A session whose only prompts are `log-sessions` runs is skipped. A side chat prints
   `btw of: <main session id>`; another fork prints `forked from: <session id>` (read from the
   transcript's `derived-from` record). When the parent chain reaches a session that also has activity
   that day, the collector prints `group: <root session id>`. Messages a fork copied from its parent
   are deduped, so each message is listed once, under the oldest session that has it. Read it in parts if long; raise `--max-chars`
   only when a session's outcome is unclear. Subagents are skipped and forked / continued sessions
   are deduped. A session spanning several days appears on each day with that day's messages only.
3. Write the file for that date with [reference/log-template.md](reference/log-template.md):
   - One `##` section per session, in start-time order. Keep both tables of the template:
     the info table (專案, Branch, 時間, Ticket, Session) and the work table (做了什麼, 結果, 未完成／待辦).
     Put several items in one cell as `• item<br>• item`; never leave a cell empty.
   - Table layout, exactly as the template: header row empty (`|  |  |` then `|---|---|`; the VS Code
     `markdown-table-style` extension hides it), first-column labels in bold (`| **專案** |`), and a
     `<br/>` line (with a blank line on each side) between the two tables, after the work table, and
     after the last btw blockquote, so each section ends with `<br/>` before the `---` divider.
   - btw / side chat (`btw of: <id>`): no section of its own. Add it as a `> **btw**` blockquote at the
     **end** of its main session's section (after the 項目 table), in start-time order if there are
     several. If the main session has no section that day, give the btw a normal section instead.
     Count btw separately in the header: `Session 數：6（另有 1 個 btw）`.
   - Fork with `group: <root id>` (e.g. a release note redone from an earlier point, or a desktop
     session continued under a new id): no section of its own. Add it as a `> **fork**` blockquote at the
     end of the root session's section, same shape as btw (time, session id, 做了什麼 / 結果 /
     未完成／待辦). Order btw and fork blockquotes by start time; each blockquote is followed by `<br/>`.
     Count forks with btw in the header: `Session 數：9（另有 1 個 btw、2 個 fork）`.
   - A fork whose parent has no activity that day keeps its own section; add `（fork 自 \`<id>\`）` to
     the Session row.
   - Escape `|` inside table cells as `\|`.
   - Project name: the last meaningful folder of the cwd (e.g. `jason-plugins`, the ticket folder name).
   - Ticket: keep only real ticket / SR numbers from the candidates; `-` if none.
   - 結果: concrete outputs only (commit hash, file path, PR, email sent or drafted, decision).
   - 未完成／待辦: what the transcript shows as unfinished, unverified or waiting on someone.
   - A date with no sessions gets **no file**. Skip it.
   - 狀態 line: `已完成` for past dates; `進行中：…` for today's `x` file.
4. Delete every file listed in `delete` (old `x` files whose date is now finished, or an outdated
   `x` / final file for the same date) after the new file is written.
5. Report: the PC folder, the date range, files written and deleted, days skipped for having no sessions,
   and per day the session count. Do not paste the logs into chat.

## Limits

- Only this PC's Windows transcripts (`%USERPROFILE%\.claude\projects`) are read. Sessions run inside WSL
  live in the WSL home and are not logged; run `/sync:sync-wsl` first to copy them over. Cloud sessions
  and other accounts are not included either.

## Rules

- Write in Traditional Chinese (Hong Kong / Taiwan wording); keep technical terms, commands, file names
  and identifiers in English.
- Record only what the transcripts show. Never invent outcomes; if a turn has no final reply, write that
  the session ended unfinished.
- Redact secrets (passwords, tokens, keys) if any appear in the transcripts.
- Include the current session in today's `x` file (unless it only ran this skill); it will be completed on
  the next run.
- Do not edit finished `YYYYMMDD.md` files other than those in the planned range.
