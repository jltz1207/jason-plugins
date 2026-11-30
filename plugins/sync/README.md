# sync

Keep Claude Code sessions reachable across environments and accounts on this computer.

- **sync-wsl**: two-way sync of session transcripts between WSL2 and Windows, so `/resume` on either side lists every session.
- **sync-all-desk-session**: bring Claude desktop app (Code tab) sessions from other Claude accounts, signed in on the same Windows user, into the current account's sidebar.

## Install

```
/plugin install sync --marketplace jltz1207/jason-plugins
```

Install it on both the WSL and the Windows Claude Code if you want to run `sync-wsl` from either side.

## Skills

| Skill | Command | Output |
|---|---|---|
| sync-wsl | `/sync:sync-wsl [--apply] [--include-active]` | Dry-run plan, then (after confirmation) copies sessions both ways and reports copied / updated / conflict counts |
| sync-all-desk-session | `/sync:sync-all-desk-session [--apply] [--update] [--undo]` | Dry-run plan, then (after confirmation) copies other accounts' sessions into the current account and writes an undo manifest |

## sync-wsl

WSL stores transcripts in `~/.claude/projects/-mnt-c-Users-me/`, Windows in `%USERPROFILE%\.claude\projects\C--Users-me\`.
The skill copies each session to the other side, rewrites its `cwd` field (`/mnt/c/...` <-> `C:\...`), and keeps the longer copy when both sides have the same session.

- Syncs `projects/<dir>/<id>.jsonl` and its `<id>/` folder (subagent transcripts, tool results).
- Not synced: `memory/`, `file-history/`, `history.jsonl`, settings, desktop sidebar metadata.
- Sessions whose `cwd` is WSL-native (`/`, `/home/...`) cannot be opened from Windows and are skipped.
- Sessions modified in the last 5 minutes are treated as active and skipped.
- Overwritten files are backed up to `<target>/.claude/backups/session-sync/<timestamp>/`.

Script: `skills/sync-wsl/scripts/sync_sessions.py` (Python 3, stdlib only): `python3 sync_sessions.py --help`.

## sync-all-desk-session

The desktop app stores sidebar metadata per account in `%LOCALAPPDATA%\Claude-Data\claude_*\claude-code-sessions\<account>\<org>\local_<id>.json`.
The transcripts in `%USERPROFILE%\.claude\projects\` are shared by all accounts, so copying the metadata is enough.

- Only `local_*.json` is copied; deleted sessions and the archive index are not.
- Sessions with no transcript in `.claude\projects` are skipped.
- Each `--apply` writes `%USERPROFILE%\.claude\backups\desk-session-sync\<timestamp>\manifest.json`; `--undo` reverts the latest run.
- Restart the desktop app after a sync to see the sessions.
- Relies on the desktop app's undocumented folder layout.

Script: `skills/sync-all-desk-session/scripts/sync_desk_sessions.py` (Python 3, stdlib only): `python sync_desk_sessions.py --help`.
