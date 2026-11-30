# sync

Bring Claude desktop app (Code tab) sessions from other Claude accounts, signed in on the same Windows user, into the current account's sidebar.

The desktop app stores sidebar metadata per account in `%LOCALAPPDATA%\Claude-Data\claude_*\claude-code-sessions\<account>\<org>\local_<id>.json`.
The transcripts in `%USERPROFILE%\.claude\projects\` are shared by all accounts, so copying the metadata is enough.

## Install

```
/plugin install sync --marketplace jltz1207/jason-plugins
```

## Skills

| Skill | Command | Output |
|---|---|---|
| sync-all-desk-session | `/sync:sync-all-desk-session [--apply] [--update] [--undo]` | Dry-run plan, then (after confirmation) copies other accounts' sessions into the current account and writes an undo manifest |

## Notes

- Only `local_*.json` is copied; deleted sessions and the archive index are not.
- Sessions with no transcript in `.claude\projects` are skipped.
- Each `--apply` writes `%USERPROFILE%\.claude\backups\desk-session-sync\<timestamp>\manifest.json`; `--undo` reverts the latest run.
- Restart the desktop app after a sync to see the sessions.
- Relies on the desktop app's undocumented folder layout.

The script is `skills/sync-all-desk-session/scripts/sync_desk_sessions.py` (Python 3, stdlib only): `python sync_desk_sessions.py --help`.
