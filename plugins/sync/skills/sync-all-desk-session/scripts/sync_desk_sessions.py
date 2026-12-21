#!/usr/bin/env python3
"""Copy Claude desktop app (Code tab) sessions from other signed-in accounts
into the current account's sidebar.

The desktop app keeps per-account sidebar metadata under
  %APPDATA%\\Claude\\claude-code-sessions\\<account>\\<org>\\local_<id>.json
(older builds: %LOCALAPPDATA%\\Claude-Data\\claude_*\\claude-code-sessions\\...)
while the transcripts live in %USERPROFILE%\\.claude\\projects\\<dir>\\<cliSessionId>.jsonl,
which every account on the same Windows user already shares. Copying the
local_*.json files into the current <account>\\<org> folder makes those
sessions show up in the current account's sidebar.

Dry-run by default; pass --apply to write. --undo removes what the last run
copied. Standard library only.
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

SESSION_GLOB = "local_*.json"
CLI_ID = re.compile(r'"cliSessionId"\s*:\s*"([0-9a-fA-F-]+)"')
LAST_ACTIVITY = re.compile(r'"lastActivityAt"\s*:\s*(\d+)')
TITLE = re.compile(r'"title"\s*:\s*"((?:[^"\\]|\\.)*)"')
UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")


# ---------- locating folders ----------

def default_sessions_roots():
    """Known layouts, newest first:
      %APPDATA%\\Claude\\claude-code-sessions                      (current)
      %LOCALAPPDATA%\\Claude-Data\\claude_*\\claude-code-sessions  (older)
    Only roots that actually hold an <account>/<org> folder count.
    """
    candidates = []
    appdata = os.environ.get("APPDATA")
    if appdata:
        candidates.append(Path(appdata) / "Claude" / "claude-code-sessions")
    local = os.environ.get("LOCALAPPDATA")
    if local:
        candidates += sorted((Path(local) / "Claude-Data").glob("claude_*/claude-code-sessions"))
    return [p for p in candidates if p.is_dir() and any(account_folders(p))]


def read_config_ids(sessions_root):
    """Fallback when not run from the desktop app: config.json beside the root."""
    cfg = sessions_root.parent / "config.json"
    try:
        text = cfg.read_text(encoding="utf-8")
    except OSError:
        return None, None
    acct = re.search(r'"lastKnownAccountUuid"\s*:\s*"([0-9a-f-]+)"', text)
    org = re.search(r'"orgUuid"\s*:\s*"([0-9a-f-]+)"', text)
    return (acct.group(1) if acct else None), (org.group(1) if org else None)


def resolve_target(sessions_root, target_arg):
    if target_arg:
        acct, _, org = target_arg.replace("\\", "/").partition("/")
        return acct, org
    acct = os.environ.get("CLAUDE_CODE_ACCOUNT_UUID")
    org = os.environ.get("CLAUDE_CODE_ORGANIZATION_UUID")
    if acct and org:
        return acct, org
    return read_config_ids(sessions_root)


def account_folders(sessions_root):
    """Yield (account, org, path) for every <account>/<org> folder."""
    for a in sorted(sessions_root.iterdir()):
        if not (a.is_dir() and UUID.match(a.name)):
            continue
        for o in sorted(a.iterdir()):
            if o.is_dir() and UUID.match(o.name):
                yield a.name, o.name, o


def transcript_index(projects_root):
    ids = set()
    if projects_root.is_dir():
        for p in projects_root.glob("*/*.jsonl"):
            ids.add(p.stem)
    return ids


# ---------- per-file info ----------

def read_meta(path):
    text = path.read_text(encoding="utf-8", errors="replace")
    cli = CLI_ID.search(text)
    last = LAST_ACTIVITY.search(text)
    title = TITLE.search(text)
    return {
        "cli": cli.group(1) if cli else None,
        "last": int(last.group(1)) if last else 0,
        "title": json.loads(f'"{title.group(1)}"') if title else "(untitled)",
    }


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


# ---------- plan / apply ----------

def build_plan(sessions_root, target, projects_root, update):
    t_acct, t_org = target
    tdir = sessions_root / t_acct / t_org
    have_transcript = transcript_index(projects_root)
    plan = {"copy": [], "update": [], "same": 0, "older": 0, "no_transcript": [], "dupe": 0}
    seen = set()
    sources = [(a, o, p) for a, o, p in account_folders(sessions_root) if (a, o) != (t_acct, t_org)]
    for acct, org, sdir in sources:
        for src in sorted(sdir.glob(SESSION_GLOB)):
            meta = read_meta(src)
            item = {"src": src, "dst": tdir / src.name, "from": f"{acct}/{org}", **meta}
            if src.name in seen:  # same session in two other accounts: first one wins
                plan["dupe"] += 1
                continue
            seen.add(src.name)
            if not meta["cli"] or meta["cli"] not in have_transcript:
                plan["no_transcript"].append(item)
                continue
            dst = item["dst"]
            if not dst.exists():
                plan["copy"].append(item)
            elif sha(src) == sha(dst):
                plan["same"] += 1
            elif update and meta["last"] > read_meta(dst)["last"]:
                plan["update"].append(item)
            else:
                plan["older"] += 1
    return tdir, sources, plan


def manifest_dir():
    return Path.home() / ".claude" / "backups" / "desk-session-sync"


def apply_plan(tdir, plan):
    stamp = time.strftime("%Y%m%d-%H%M%S")
    mdir = manifest_dir() / stamp
    mdir.mkdir(parents=True, exist_ok=True)
    record = {"target": str(tdir), "copied": [], "updated": []}
    for item in plan["copy"]:
        shutil.copy2(item["src"], item["dst"])
        record["copied"].append(item["dst"].name)
    for item in plan["update"]:
        shutil.copy2(item["dst"], mdir / item["dst"].name)  # back up the version replaced
        shutil.copy2(item["src"], item["dst"])
        record["updated"].append(item["dst"].name)
    (mdir / "manifest.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    return mdir


def undo_last():
    runs = sorted(p for p in manifest_dir().glob("*/manifest.json")) if manifest_dir().is_dir() else []
    if not runs:
        print("No previous run to undo.")
        return 1
    mfile = runs[-1]
    rec = json.loads(mfile.read_text(encoding="utf-8"))
    tdir = Path(rec["target"])
    removed = restored = 0
    for name in rec["copied"]:
        p = tdir / name
        if p.exists():
            p.unlink()
            removed += 1
    for name in rec["updated"]:
        backup = mfile.parent / name
        if backup.exists():
            shutil.copy2(backup, tdir / name)
            restored += 1
    mfile.rename(mfile.with_name("manifest.undone.json"))
    print(f"Undid run {mfile.parent.name}: removed {removed}, restored {restored} in {tdir}")
    return 0


# ---------- main ----------

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--apply", action="store_true", help="write changes (default: dry-run)")
    ap.add_argument("--update", action="store_true",
                    help="also replace sessions already copied when the source has newer activity")
    ap.add_argument("--undo", action="store_true", help="revert the most recent --apply run")
    ap.add_argument("--target", help="target as <accountUuid>/<orgUuid> (default: current account)")
    ap.add_argument("--sessions-root", type=Path, help="claude-code-sessions folder (default: auto-detect)")
    ap.add_argument("--projects-root", type=Path, default=Path.home() / ".claude" / "projects")
    ap.add_argument("-v", "--verbose", action="store_true", help="list every session")
    args = ap.parse_args()

    if args.undo:
        return undo_last()

    roots = [args.sessions_root] if args.sessions_root else default_sessions_roots()
    if not roots:
        print("No claude-code-sessions folder found (looked in %APPDATA%\\Claude and "
              "%LOCALAPPDATA%\\Claude-Data\\claude_*). Pass --sessions-root.")
        return 1
    if len(roots) > 1:
        print("Several sessions roots found; pass --sessions-root:")
        for r in roots:
            print(f"  {r}")
        return 1
    root = roots[0]

    target = resolve_target(root, args.target)
    if not all(target):
        print("Cannot tell the current account; pass --target <accountUuid>/<orgUuid>.")
        return 1
    if not (root / target[0] / target[1]).is_dir():
        print(f"Target folder not found: {root / target[0] / target[1]}")
        return 1

    tdir, sources, plan = build_plan(root, target, args.projects_root, args.update)
    print(f"Sessions root : {root}")
    print(f"Target        : {target[0]}/{target[1]}")
    print(f"Sources       : {', '.join(f'{a}/{o}' for a, o, _ in sources) or '(none)'}")
    print(f"To copy       : {len(plan['copy'])}")
    print(f"To update     : {len(plan['update'])}" + ("" if args.update else " (pass --update to enable)"))
    print(f"Already same  : {plan['same']}")
    print(f"Target newer / differs, kept : {plan['older']}")
    print(f"No transcript, skipped       : {len(plan['no_transcript'])}")
    if plan["dupe"]:
        print(f"Duplicate across sources     : {plan['dupe']}")

    if args.verbose:
        for label in ("copy", "update", "no_transcript"):
            for it in plan[label]:
                print(f"  [{label}] {it['src'].name}  {it['title'][:70]}")

    if not args.apply:
        print("\nDry-run only. Re-run with --apply to write.")
        return 0
    if not plan["copy"] and not plan["update"]:
        print("\nNothing to write.")
        return 0
    mdir = apply_plan(tdir, plan)
    print(f"\nWrote {len(plan['copy'])} new, {len(plan['update'])} updated.")
    print(f"Manifest: {mdir / 'manifest.json'} (undo with --undo)")
    print("Quit and reopen the Claude desktop app to see them in the sidebar.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
