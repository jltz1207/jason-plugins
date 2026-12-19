---
name: sync-all-desk-session
description: Copy every Claude desktop app (Code tab) session from the other Claude accounts signed in on this Windows user into the current account's sidebar. Use when the user runs /sync:sync-all-desk-session, or asks to sync / import / move desktop sessions from an old or other Claude account to the current one, or says sessions from another account are missing in the desktop sidebar.
argument-hint: "[--apply] [--update] [--undo]"
---

# /sync:sync-all-desk-session

Make sessions created under other Claude accounts (same Windows user, same computer) appear in the current account's desktop sidebar.

## How it works

- Transcripts: `%USERPROFILE%\.claude\projects\<dir>\<cliSessionId>.jsonl`, already shared by every account on this Windows user. Not touched.
- Sidebar metadata: `%APPDATA%\Claude\claude-code-sessions\<accountUuid>\<orgUuid>\local_<id>.json`, one folder per account (older app builds: `%LOCALAPPDATA%\Claude-Data\claude_*\claude-code-sessions\...`; the script checks both).
- The script copies the other accounts' `local_*.json` into the current account's folder. The current account comes from `CLAUDE_CODE_ACCOUNT_UUID` / `CLAUDE_CODE_ORGANIZATION_UUID` (set inside the desktop app), else `config.json`.

## Script

`scripts/sync_desk_sessions.py` beside this file (Python 3, stdlib only, Windows):

```
python <skill-dir>\scripts\sync_desk_sessions.py [--apply] [--update] [--undo] [--target <acct>/<org>] [-v]
```

- default: dry-run
- `--apply`: copy sessions the current account does not have yet
- `--update`: also replace already-copied sessions whose source has newer `lastActivityAt` (old version backed up)
- `--undo`: revert the most recent `--apply` run (manifest in `%USERPROFILE%\.claude\backups\desk-session-sync\<timestamp>\`)

## Steps

1. Run a dry-run with `-v` (add `--update` if the user passed it).
2. Summarise in Traditional Chinese: source accounts, how many sessions to copy / update, how many skipped (already there, no transcript). Show a few titles.
3. Ask before writing, unless the user already passed `--apply`. Then run with `--apply` and the same flags.
4. Report the counts and the manifest path. Tell the user to quit and reopen the desktop app to see the sessions, and that `--undo` reverts the run.

## Rules

- Never delete or edit anything in the source account folders, and never copy `deleted_*` or `archived-sessions.idx`.
- Sessions without a transcript in `.claude\projects` are skipped: the sidebar entry would open nothing.
- Warn the user not to continue the same session from two accounts at the same time: both write to the same `.jsonl`.
- Remote MCP connectors recorded in a session belong to the old account and may not work in the current one.
- This relies on the desktop app's internal file layout, which is undocumented and may change. If the folder layout does not match, stop and tell the user instead of guessing.
- Different Windows users (other `C:\Users\<name>`) are out of scope: their transcripts are not shared and their paths differ.
