"""Collect Claude Code session activity for the log-sessions skill.

Usage:
  python collect_sessions.py plan    [--log-dir DIR] [--days N]
  python collect_sessions.py collect YYYY-MM-DD [--root DIR] [--max-chars N]

plan    : decide which dates to scan. Logs live in session-logs/<PC name>/.
          No log yet -> the last N days (default 7, today included). Otherwise
          from the latest logged date (an unfinished "x" file or a finished one)
          to today, inclusive. Days without sessions get no file.
          Prints JSON: dates, file name per date, and stale "x" files to delete.
collect : print a digest of every session that has messages on that local date
          (all projects under ~/.claude/projects, subagents skipped,
          messages replayed in forked / continued sessions deduped).
Standard library only.
"""
import argparse, datetime as dt, json, os, platform, re, sys
from pathlib import Path

NAME = re.compile(r"^(\d{8})(x?)\.md$")
TICKET = re.compile(r"(?:LOG[\\/ ]?IT|LOG|IT|SR)[-_ \\/#]?\d{3,}", re.I)


def tickets_in(s):
    """LOGIT047857, LOG\\IT\\047955, SR0862 ... -> normalised upper-case ids."""
    return {re.sub(r"[-_ \\/#]", "", m).upper() for m in TICKET.findall(s or "")}


def pc_name():
    """Computer name, used as the log folder so each PC keeps its own logs."""
    return os.environ.get("COMPUTERNAME") or platform.node() or "unknown-pc"


def default_log_dir():
    return Path.home() / "Documents" / "Jason-storage" / "session-logs" / pc_name()


def plan(a):
    today = dt.date.today()
    log_dir = Path(a.log_dir)
    logs = {}
    if log_dir.is_dir():
        for f in log_dir.iterdir():
            m = NAME.match(f.name)
            if m:
                logs.setdefault(dt.datetime.strptime(m[1], "%Y%m%d").date(), []).append(f.name)
    if logs:
        start = max(logs)
    else:
        start = today - dt.timedelta(days=a.days - 1)
    dates, d = [], start
    while d <= today:
        dates.append(d)
        d += dt.timedelta(days=1)
    out = {
        "today": today.isoformat(),
        "pc": pc_name(),
        "log_dir": str(log_dir),
        "first_run": not logs,
        "dates": [
            {
                "date": x.isoformat(),
                "file": x.strftime("%Y%m%d") + ("x" if x == today else "") + ".md",
                "existing": sorted(logs.get(x, [])),
            }
            for x in dates
        ],
    }
    # an "x" file for a date that is now over must be replaced by the final file
    out["delete"] = [n for x in dates for n in logs.get(x, [])
                     if n != (x.strftime("%Y%m%d") + ("x" if x == today else "") + ".md")]
    print(json.dumps(out, ensure_ascii=False, indent=2))


def local(ts):
    try:
        return dt.datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone()
    except (ValueError, AttributeError):
        return None


def text_of(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(c.get("text", "") for c in content
                         if isinstance(c, dict) and c.get("type") == "text")
    return ""


def is_noise(s):
    s = s.strip()
    return (not s or s.startswith(("<system-reminder>", "<command-", "<local-command",
                                   "[Request interrupted", "Caveat:", "<task-notification",
                                   "This session is being continued from a previous")))


def clip(s, n):
    s = " ".join(s.split())
    return s if len(s) <= n else s[:n] + " …"


def collect(a):
    day = dt.date.fromisoformat(a.date)
    sessions, seen = [], set()
    for f in sorted(Path(a.root).glob("*/*.jsonl")):
        if dt.date.fromtimestamp(f.stat().st_mtime) < day:
            continue  # untouched since before that day
        events, cwd, branch, title, last_a, tickets = [], None, None, None, None, set()
        try:
            fh = f.open(encoding="utf-8", errors="replace")
        except OSError:
            continue
        with fh:
            for line in fh:
                try:
                    o = json.loads(line)
                except ValueError:
                    continue
                if o.get("type") in ("summary", "custom-title", "ai-title"):
                    title = o.get("customTitle") or o.get("aiTitle") or o.get("summary") or title
                if o.get("isSidechain") or o.get("type") not in ("user", "assistant"):
                    continue
                t = local(o.get("timestamp", ""))
                if not t or t.date() != day or o.get("isCompactSummary"):
                    continue
                uid = o.get("uuid")
                if uid in seen:
                    continue
                seen.add(uid)
                cwd = o.get("cwd") or cwd
                branch = o.get("gitBranch") or branch
                txt = text_of((o.get("message") or {}).get("content"))
                if o["type"] == "user":
                    if o.get("isMeta") or is_noise(txt):
                        continue
                    if last_a:
                        events.append(("A", *last_a))
                        last_a = None
                    events.append(("U", t, txt))
                    tickets |= tickets_in(txt)
                elif txt.strip():
                    last_a = (t, txt)  # keep only the turn's final text
                    tickets |= tickets_in(txt)
        if last_a:
            events.append(("A", *last_a))
        if any(e[0] == "U" for e in events):
            tickets |= tickets_in(cwd)
            sessions.append((events[0][1], f, cwd, branch, title, events, tickets))

    sessions.sort(key=lambda s: s[0])
    print(f"# Activity on {day.isoformat()} - {len(sessions)} session(s)\n")
    for start, f, cwd, branch, title, events, tickets in sessions:
        print(f"## {title or '(untitled)'}")
        print(f"- project: {cwd or f.parent.name}  branch: {branch or '-'}")
        print(f"- session: {f.stem}  time: {start:%H:%M}-{events[-1][1]:%H:%M}  "
              f"prompts: {sum(e[0] == 'U' for e in events)}")
        print(f"- ticket candidates: {', '.join(sorted(tickets)) or '-'}")
        for kind, t, txt in events:
            print(f"  [{t:%H:%M}] {'USER' if kind == 'U' else 'CLAUDE'}: {clip(txt, a.max_chars)}")
        print()


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan")
    p.add_argument("--log-dir", default=str(default_log_dir()))
    p.add_argument("--days", type=int, default=7)
    c = sub.add_parser("collect")
    c.add_argument("date")
    c.add_argument("--root", default=str(Path.home() / ".claude" / "projects"))
    c.add_argument("--max-chars", type=int, default=400)
    a = ap.parse_args()
    plan(a) if a.cmd == "plan" else collect(a)


if __name__ == "__main__":
    main()
