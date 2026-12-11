---
name: daily-recap
description: Summarise what was done on one day across every Claude Code session (CLI, desktop app, all projects). Defaults to yesterday; accepts an optional date. Use when the user runs /journal:daily-recap, or asks what they did yesterday / on a date, for a daily summary, work log or stand-up recap.
argument-hint: "[YYYY-MM-DD | today | yesterday]"
---

# /journal:daily-recap

Recap one day's work from all session transcripts in `%USERPROFILE%\.claude\projects\*\*.jsonl`.

## Steps

1. Resolve the date from the argument: none → yesterday; `today`; a relative phrase ("last Friday", "3 days ago") → compute it from today's date; otherwise `YYYY-MM-DD`.
2. Run the collector (Python 3, stdlib only):
   ```
   python <skill-dir>/scripts/collect_day.py <YYYY-MM-DD> > <scratchpad>/recap.txt
   ```
   It keeps only messages whose timestamp falls on that local date, skips subagents, system noise and compaction summaries, and dedupes messages replayed in forked / continued sessions. Each session lists its project, branch, time span, every user prompt and Claude's final reply per turn (clipped to `--max-chars`, default 400).
3. Read the output file. If it is long, read it in parts; raise `--max-chars` only when a session's outcome is unclear.
4. Write the recap in Traditional Chinese, grouped by **project / topic** (merge sessions on the same task), not by session:
   - `## <date>（星期X）` and a one-line overall summary
   - per topic: what was done, outcome (commits, files, SQL, decisions), and what is still open / not verified
   - a short `待辦` list at the end, from unfinished items
   - total sessions and rough working hours (first → last timestamp)
5. Show the recap in chat. Don't write a file unless asked.

## Rules

- Report only what the transcripts show; never invent outcomes. If a turn has no final reply, say it ended unfinished.
- Skip the current recap session itself.
- If no session matches the date, say so and mention the nearest dates that have activity (check file mtimes).
