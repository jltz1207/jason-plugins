"""Collect every Claude Code session activity on one local date.

Usage: python collect_day.py [YYYY-MM-DD] [--root DIR] [--max-chars N]
Default date: yesterday (local time). Scans <root>/*/*.jsonl and subagent
transcripts are skipped. Prints a compact digest grouped by project/session.
"""
import argparse, datetime as dt, json, os, sys
from pathlib import Path

def local_date(ts):
    try:
        t = dt.datetime.fromisoformat(ts.replace("Z", "+00:00"))
        return t.astimezone().date(), t.astimezone()
    except Exception:
        return None, None

def text_of(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(c.get("text", "") for c in content
                         if isinstance(c, dict) and c.get("type") == "text")
    return ""

def is_noise(s):
    s = s.strip()
    return (not s or s.startswith("<system-reminder>") or s.startswith("<command-")
            or s.startswith("<local-command") or s.startswith("[Request interrupted")
            or s.startswith("Caveat:")
            or s.startswith("This session is being continued from a previous"))

def clip(s, n):
    s = " ".join(s.split())
    return s if len(s) <= n else s[:n] + " …"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("date", nargs="?")
    ap.add_argument("--root", default=str(Path.home() / ".claude" / "projects"))
    ap.add_argument("--max-chars", type=int, default=400)
    a = ap.parse_args()
    day = (dt.date.fromisoformat(a.date) if a.date
           else dt.date.today() - dt.timedelta(days=1))
    sys.stdout.reconfigure(encoding="utf-8")

    sessions, seen = [], set()
    files = sorted(Path(a.root).glob("*/*.jsonl"), key=lambda p: p.stat().st_mtime)
    for f in files:
        if dt.date.fromtimestamp(f.stat().st_mtime) < day:
            continue  # untouched since before that day
        events, cwd, branch, title = [], None, None, None
        last_assistant = None
        try:
            lines = f.open(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for line in lines:
            try:
                o = json.loads(line)
            except ValueError:
                continue
            if o.get("type") in ("summary", "custom-title", "ai-title"):
                title = o.get("summary") or o.get("customTitle") or o.get("aiTitle") or title
            if o.get("isSidechain") or o.get("type") not in ("user", "assistant"):
                continue
            d, t = local_date(o.get("timestamp", ""))
            if d != day or o.get("isCompactSummary"):
                continue
            uid = o.get("uuid")
            if uid in seen:
                continue  # replayed in a forked / continued session
            seen.add(uid)
            cwd = o.get("cwd") or cwd
            branch = o.get("gitBranch") or branch
            msg = o.get("message") or {}
            txt = text_of(msg.get("content"))
            if o["type"] == "user":
                if o.get("isMeta") or is_noise(txt):
                    continue
                if last_assistant:
                    events.append(("A", *last_assistant)); last_assistant = None
                events.append(("U", t, txt))
            elif txt.strip():
                last_assistant = (t, txt)  # keep only the turn's final text
        if last_assistant:
            events.append(("A", *last_assistant))
        if any(e[0] == "U" for e in events):
            sessions.append((events[0][1], f, cwd, branch, title, events))

    sessions.sort(key=lambda s: s[0])
    print(f"# Activity on {day.isoformat()} — {len(sessions)} session(s)\n")
    for start, f, cwd, branch, title, events in sessions:
        end = events[-1][1]
        print(f"## {title or '(untitled)'}")
        print(f"- project: {cwd or f.parent.name}  branch: {branch or '-'}")
        print(f"- session: {f.stem}  time: {start:%H:%M}–{end:%H:%M}  prompts: {sum(e[0]=='U' for e in events)}")
        for kind, t, txt in events:
            print(f"  [{t:%H:%M}] {'USER' if kind=='U' else 'CLAUDE'}: {clip(txt, a.max_chars)}")
        print()

if __name__ == "__main__":
    main()
