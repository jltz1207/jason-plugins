"""Collect Claude Code session activity for the log-sessions skill.

Usage:
  python collect_sessions.py plan    [--log-dir DIR] [--days N]
  python collect_sessions.py collect YYYY-MM-DD [--root DIR] [--max-chars N]

plan    : decide which dates to scan. Logs live in session-logs/<PC name>/.
          No log yet -> the last N days (default 7, today included). Otherwise
          from the latest log to today: an unfinished "x" day is redone, a
          finished day is complete so the scan starts the day after it.
          Days without sessions get no file.
          Prints JSON: dates, file name per date, and stale "x" files to delete.
collect : print a digest of every session that has messages on that local date;
          a side chat ("btw: ..." / "Side chat") prints "btw of: <main session id>",
          another fork prints "forked from: <session id>" (from the transcript's
          derived-from record, or a leading parent id)
          (all projects under ~/.claude/projects, subagents skipped,
          messages replayed in forked / continued sessions deduped).
Standard library only.
"""
import argparse, datetime as dt, json, os, platform, re, sys
from pathlib import Path

NAME = re.compile(r"^(\d{8})(x?)\.md$")
# Upper case only, not glued to a preceding letter: avoids "log 20261212", "it 2026", "Split 123".
TICKET = re.compile(r"(?<![A-Za-z])(?:LOG[\\/ ]?IT|LOG|IT|SR)[-_ \\/#]?\d{3,}")
COMMAND = re.compile(r"<command-name>\s*(/[^<\s]+)\s*</command-name>")
COMMAND_ARGS = re.compile(r"<command-args>(.*?)</command-args>", re.S)
SELF = "log-sessions"  # sessions that only ran this skill are skipped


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
        latest = max(logs)
        # an unfinished "x" day is redone; a finished day is complete, so start after it
        unfinished = any(n.endswith("x.md") for n in logs[latest])
        start = latest if unfinished else latest + dt.timedelta(days=1)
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


def command_of(s):
    """'<command-name>/skh:release-notes</command-name>...<command-args>x</command-args>'
    -> ('/skh:release-notes', 'x'); None if s is not a slash command."""
    m = COMMAND.search(s)
    if not m:
        return None
    a = COMMAND_ARGS.search(s)
    return m[1], (a[1].strip() if a else "")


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
    # oldest transcript first, so history a fork copied is kept under the original session
    for f in sorted(Path(a.root).glob("*/*.jsonl"), key=lambda p: p.stat().st_ctime):
        if dt.date.fromtimestamp(f.stat().st_mtime) < day:
            continue  # untouched since before that day
        events, cwd, branch, title, last_a, tickets = [], None, None, None, None, set()
        parent = None  # a btw copies its parent's records first, under the parent's id
        fork_of = None  # last "fork" entry of the latest derived-from record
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
                if parent is None and o.get("sessionId"):
                    parent = o["sessionId"] if o["sessionId"] != f.stem else ""
                if o.get("type") == "derived-from":
                    forks = [d.get("id") for d in o.get("sessions") or []
                             if isinstance(d, dict) and d.get("via") == "fork" and d.get("id") != f.stem]
                    if forks:
                        fork_of = forks[-1]
                if o.get("type") in ("summary", "custom-title", "ai-title"):
                    title = o.get("customTitle") or o.get("aiTitle") or o.get("summary") or title
                if o.get("isSidechain") or o.get("type") not in ("user", "assistant"):
                    continue
                t = local(o.get("timestamp", ""))
                if not t or t.date() != day or o.get("isCompactSummary"):
                    continue
                txt = text_of((o.get("message") or {}).get("content"))
                # a fork copies history with new uuids: dedupe by uuid and by (time, role, text)
                keys = {o.get("uuid"), (o.get("timestamp"), o["type"], txt[:300])} - {None}
                if keys & seen:
                    continue
                seen |= keys
                cwd = o.get("cwd") or cwd
                branch = o.get("gitBranch") or branch
                if o["type"] == "user":
                    if o.get("isMeta"):
                        continue
                    cmd = command_of(txt) if txt.lstrip().startswith("<command-") else None
                    if cmd:
                        name, args = cmd
                        if not args and ":" not in name and name != "/" + SELF:
                            continue  # built-in command without content, e.g. /export
                        txt = f"{name} {args}".strip()
                    elif is_noise(txt):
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
        prompts = [e[2] for e in events if e[0] == "U"]
        if prompts and all(p.split()[0].endswith(SELF) for p in prompts):
            continue  # only ran log-sessions itself
        if prompts:
            tickets |= tickets_in(cwd)
            sessions.append((events[0][1], f, cwd, branch, title, events, tickets, parent or fork_of))

    sessions.sort(key=lambda s: s[0])
    parents = {s[1].stem: s[7] for s in sessions}

    def root_of(sid):
        """Oldest ancestor of sid that also has activity on this day (sid itself if none)."""
        seen_ids = {sid}
        while parents.get(sid) in parents and parents[sid] not in seen_ids:
            sid = parents[sid]
            seen_ids.add(sid)
        return sid

    print(f"# Activity on {day.isoformat()} - {len(sessions)} session(s)\n")
    for start, f, cwd, branch, title, events, tickets, parent in sessions:
        btw = bool(parent) and (title or "").lower().startswith(("btw", "side chat"))
        print(f"## {title or '(untitled)'}")
        if parent:
            print(f"- {'btw of' if btw else 'forked from'}: {parent}")
        root = root_of(f.stem)
        if root != f.stem:
            print(f"- group: {root}  (write under that session's section)")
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
