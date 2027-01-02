"""Question bank, spacing schedule and weekly issue for the /notes:recall skill.

All state lives in <vault>/_review/:
  config.json      topics, excluded files, issue size
  questions.json   every question, its schedule and the dates it was read
  issues/*         one generated issue per date, as .md and .html

Standard library only. Usage: python recall.py --vault <vault> <command>
"""

import argparse
import fnmatch
import hashlib
import html
import json
import os
import sys
import threading
import webbrowser
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from issue_html import issue_page

# Days until the question returns after it was read 1, 2, 3, 4 times.
# Reading it once more after the last interval graduates it.
INTERVALS = [7, 21, 56, 140]
# A weekly session drifts by a day or two; do not push a question back a whole week for that.
DUE_WINDOW_DAYS = 2
PORT = 8765
REQUIRED = ("note", "section", "type", "question", "answer")

DEFAULT_CONFIG = {
    "topics": [],
    "exclude": ["README.md", "CLAUDE.md", "CONTRIBUTING.md", "progress.md", "gap-analysis.md"],
    "issue_size": 12,
}


def fail(message):
    sys.exit(f"error: {message}")


def read_json(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def write_text(path, text):
    """Write through a temp file so an interrupted run cannot truncate the history."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(text, encoding="utf-8", newline="\n")
    os.replace(temp, path)


def write_json(path, data):
    write_text(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def note_hash(path):
    # Normalise line endings: git may check the same note out as CRLF or LF.
    return hashlib.sha1(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()[:12]


def read_since(question, day):
    """Has the question been read in the issue published on `day`?"""
    return bool(question["history"]) and question["history"][-1]["date"] >= day


class Bank:
    def __init__(self, vault):
        self.vault = vault
        self.root = vault / "_review"
        self.config = {**DEFAULT_CONFIG, **read_json(self.root / "config.json", {})}
        self.data = read_json(self.root / "questions.json", {"questions": [], "issues": {}})
        self.by_id = {q["id"]: q for q in self.data["questions"]}

    def save(self):
        write_json(self.root / "questions.json", self.data)

    def get(self, question_id):
        if question_id not in self.by_id:
            fail(f"unknown question id: {question_id}")
        return self.by_id[question_id]

    def due(self, today):
        limit = (today + timedelta(days=DUE_WINDOW_DAYS)).isoformat()
        active = [q for q in self.data["questions"] if q["status"] == "active"]
        # Reviews before never-asked questions, then the most overdue first.
        return sorted(
            (q for q in active if q["due"] <= limit),
            key=lambda q: (not q["history"], q["due"], q["id"]),
        )

    def set_read(self, question, read, issue_day, today):
        """Mark a question read, or undo that, once per issue. The schedule follows from the count."""
        if question["status"] == "retired":
            fail(f"{question['id']} is retired")
        if read == read_since(question, issue_day):
            return
        if read:
            question["history"].append({"date": today.isoformat()})
        else:
            question["history"].pop()
        count = len(question["history"])
        question["status"] = "graduated" if count > len(INTERVALS) else "active"
        if not count:
            question["due"] = question["created"]
        elif count <= len(INTERVALS):
            last = date.fromisoformat(question["history"][-1]["date"])
            question["due"] = (last + timedelta(days=INTERVALS[count - 1])).isoformat()
        self.save()

    def note_state(self, question):
        path = self.vault / question["note"]
        if not path.is_file():
            return "missing"
        return "ok" if note_hash(path) == question["note_hash"] else "changed"

    def notes(self):
        for topic in self.config["topics"]:
            folder = self.vault / topic
            if not folder.is_dir():
                fail(f"topic folder not found: {topic}")
            for path in sorted(folder.rglob("*.md")):
                rel = path.relative_to(self.vault).as_posix()
                if not any(
                    fnmatch.fnmatch(path.name, p) or fnmatch.fnmatch(rel, p)
                    for p in self.config["exclude"]
                ):
                    yield topic, rel

    def latest_issue(self):
        """Return (date, ids not read yet) of the newest issue, or (None, [])."""
        if not self.data["issues"]:
            return None, []
        day = max(self.data["issues"])
        pending = [
            i
            for i in self.data["issues"][day]
            if self.by_id[i]["status"] == "active"
            and not read_since(self.by_id[i], day)
        ]
        return day, pending


def cmd_init(bank, args):
    path = bank.root / "config.json"
    if path.exists():
        fail(f"{path} already exists; edit it instead")
    for topic in args.topics:
        if not (bank.vault / topic).is_dir():
            fail(f"topic folder not found: {topic}")
    write_json(path, {**DEFAULT_CONFIG, "topics": args.topics})
    bank.save()
    print(f"created {path}")


def cmd_plan(bank, args):
    if not bank.config["topics"]:
        fail("no topics configured; run init first")
    size = bank.config["issue_size"]
    selected = bank.due(args.date)[:size]
    counts = {}
    for q in bank.data["questions"]:
        if q["status"] == "retired":
            continue
        counts[q["note"]] = counts.get(q["note"], 0) + 1
    uncovered = {}
    for topic, rel in bank.notes():
        if rel not in counts:
            uncovered.setdefault(topic, []).append(rel)
    day, pending = bank.latest_issue()
    result = {
        "date": args.date.isoformat(),
        "latest_issue": day,
        "latest_issue_pending": pending,
        "selected": [q["id"] for q in selected],
        "new_questions_needed": size - len(selected),
        "check_against_note": [
            {"id": q["id"], "note": q["note"], "state": state}
            for q in selected
            if (state := bank.note_state(q)) != "ok"
        ],
        "uncovered_notes": uncovered,
        "covered_notes": counts,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))


def validate(bank, item):
    missing = [k for k in REQUIRED if not str(item.get(k, "")).strip()]
    if missing:
        fail(f"missing {', '.join(missing)} in: {item.get('question', item)}")
    path = (bank.vault / item["note"]).resolve()
    if not path.is_relative_to(bank.vault) or not path.is_file():
        fail(f"note not found in vault: {item['note']}")
    lines = path.read_text(encoding="utf-8").splitlines()
    if not any(l.startswith("#") and l.lstrip("#").strip() == item["section"] for l in lines):
        fail(f"heading '{item['section']}' not found in {item['note']}")


def cmd_add(bank, args):
    items = json.loads(Path(args.file).read_text(encoding="utf-8"))
    asked = {q["question"] for q in bank.data["questions"]}
    for item in items:
        validate(bank, item)
        if item["question"] in asked:
            fail(f"duplicate question: {item['question']}")
        asked.add(item["question"])
    number = max((int(q["id"][1:]) for q in bank.data["questions"]), default=0)
    for item in items:
        number += 1
        question = {
            "id": f"q{number:04d}",
            **{k: item[k] for k in REQUIRED},
            "note_hash": note_hash(bank.vault / item["note"]),
            "created": args.date.isoformat(),
            "status": "active",
            "due": args.date.isoformat(),
            "history": [],
        }
        bank.data["questions"].append(question)
        print(f"{question['id']}  {question['question']}")
    bank.save()


def cmd_edit(bank, args):
    """Fix a question after its note changed; the schedule and history are kept."""
    question = bank.get(args.id)
    changes = json.loads(Path(args.file).read_text(encoding="utf-8")) if args.file else {}
    unknown = set(changes) - set(REQUIRED)
    if unknown:
        fail(f"cannot edit: {', '.join(sorted(unknown))}")
    updated = {**question, **changes}
    validate(bank, updated)
    updated["note_hash"] = note_hash(bank.vault / updated["note"])
    question.update(updated)
    bank.save()
    print(f"{args.id} now matches {question['note']}")


def cmd_retire(bank, args):
    bank.get(args.id)["status"] = "retired"
    bank.save()
    print(f"{args.id} retired")


def cmd_publish(bank, args):
    selected = bank.due(args.date)[: bank.config["issue_size"]]
    if not selected:
        fail("nothing is due; add questions first")
    day = args.date.isoformat()
    issue = bank.root / "issues" / f"{day}.md"
    if any(read_since(bank.by_id[i], day) for i in bank.data["issues"].get(day, [])):
        fail(f"issue {day} already has questions marked as read")
    # Keep questions of one folder adjacent so confusable concepts meet each other.
    selected.sort(key=lambda q: (q["note"], q["id"]))
    lines = [
        f"# 回想週刊 {day}",
        "",
        f"共 {len(selected)} 題。先憑記憶寫下或說出答案，再展開對照；"
        "用 `_review/open.cmd` 開啟網頁版，按「已讀」才會記錄進度。",
    ]
    for number, q in enumerate(selected, 1):
        label = f"第 {len(q['history']) + 1} 次" if q["history"] else "新題"
        # Obsidian and GitHub both need %20 for spaces in a link target.
        target = "../../" + q["note"].replace(" ", "%20")
        lines += [
            "",
            "---",
            f"## {number}. {q['type']}（{label}）",
            "",
            q["question"],
            "",
            "<details>",
            "<summary>答案</summary>",
            "",
            q["answer"],
            "",
            f"來源：[{Path(q['note']).name}]({target})，{html.escape(q['section'], quote=False)}",
            "",
            "</details>",
            "",
            f"<!-- {q['id']} -->",
        ]
    write_text(issue, "\n".join(lines) + "\n")
    write_text(issue.with_suffix(".html"), issue_page(day, selected))
    bank.data["issues"][day] = [q["id"] for q in selected]
    bank.save()
    print(issue)
    print(issue.with_suffix(".html"))


def cmd_show(bank, args):
    """Print questions. Answers stay hidden unless asked for."""
    ids = args.ids or bank.latest_issue()[1]
    for question_id in ids:
        q = bank.get(question_id)
        print(f"[{q['id']}] {q['type']} | {q['note']} | {q['section']}\nQ: {q['question']}")
        if args.answers:
            print(f"A: {q['answer']}")
        print()
    if not ids:
        print("no unread questions")


def cmd_serve(bank, args):
    """Serve the latest issue on this computer, so that its buttons can update questions.json."""
    lock = threading.Lock()
    host = f"127.0.0.1:{args.port}"
    url = f"http://{host}/"

    class Handler(BaseHTTPRequestHandler):
        def reply(self, status, body, kind="text/plain"):
            data = body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", f"{kind}; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.headers.get("Host") != host or self.path != "/":
                return self.reply(404, "not found")
            with lock:
                current = Bank(bank.vault)
            day = current.latest_issue()[0]
            if not day:
                return self.reply(404, "no issue published yet")
            questions = [current.by_id[i] for i in current.data["issues"][day]]
            read = {q["id"] for q in questions if read_since(q, day)}
            self.reply(200, issue_page(day, questions, read), "text/html")

        def do_POST(self):
            # Other websites cannot send this header or host without permission, so they cannot write here.
            if self.headers.get("Host") != host or self.headers.get("X-Recall") != "1" or self.path != "/read":
                return self.reply(403, "forbidden")
            try:
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                # Reload every time: Claude may have changed the bank since the server started.
                with lock:
                    current = Bank(bank.vault)
                    day = current.latest_issue()[0]
                    if body["issue"] != day or body["id"] not in current.data["issues"][day]:
                        return self.reply(409, "a newer issue exists; reload the page")
                    question = current.by_id[body["id"]]
                    current.set_read(question, bool(body["read"]), day, date.today())
            except (KeyError, TypeError, ValueError):
                return self.reply(400, "bad request")
            except SystemExit as error:
                return self.reply(409, str(error))
            result = {k: question[k] for k in ("due", "status")}
            self.reply(200, json.dumps({**result, "count": len(question["history"])}), "application/json")

        def log_message(self, *_):
            pass

    class Server(ThreadingHTTPServer):
        # On Windows address reuse would let two servers share the port.
        allow_reuse_address = False

    try:
        server = Server(("127.0.0.1", args.port), Handler)
    except OSError:
        server = None
    print(f"{url}  {'(Ctrl+C to stop)' if server else 'port in use, probably already running'}", flush=True)
    if not args.no_open:
        webbrowser.open(url)
    if server:
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


def cmd_stats(bank, args):
    questions = [q for q in bank.data["questions"] if q["status"] != "retired"]
    print(f"questions: {len(questions)}, due now: {len(bank.due(args.date))}")
    print(f"graduated: {sum(q['status'] == 'graduated' for q in questions)}")
    for topic in bank.config["topics"]:
        mine = [q for q in questions if q["note"].startswith(topic + "/")]
        counts = [sum(len(q["history"]) == n for q in mine) for n in range(len(INTERVALS) + 2)]
        print(f"{topic}: " + ", ".join(f"read {n}x: {c}" for n, c in enumerate(counts) if c))


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--vault", type=Path, required=True)
    parser.add_argument("--date", type=date.fromisoformat, default=date.today(), help="override today (testing)")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("init", help="create _review/config.json")
    p.add_argument("topics", nargs="+")
    p.set_defaults(run=cmd_init)
    p = sub.add_parser("plan", help="what is due, how many new questions are needed, candidate notes")
    p.set_defaults(run=cmd_plan)
    p = sub.add_parser("add", help="add questions from a JSON list")
    p.add_argument("file")
    p.set_defaults(run=cmd_add)
    p = sub.add_parser("edit", help="mark a question as re-checked, optionally changing fields from a JSON object")
    p.add_argument("id")
    p.add_argument("file", nargs="?")
    p.set_defaults(run=cmd_edit)
    p = sub.add_parser("retire", help="stop asking a question")
    p.add_argument("id")
    p.set_defaults(run=cmd_retire)
    p = sub.add_parser("publish", help="write the issue for today")
    p.set_defaults(run=cmd_publish)
    p = sub.add_parser("show", help="unread questions of the latest issue, or the given ids")
    p.add_argument("ids", nargs="*")
    p.add_argument("--answers", action="store_true")
    p.set_defaults(run=cmd_show)
    p = sub.add_parser("serve", help="open the latest issue in the browser and record the read buttons")
    p.add_argument("--port", type=int, default=PORT)
    p.add_argument("--no-open", action="store_true", help="do not open the browser")
    p.set_defaults(run=cmd_serve)
    p = sub.add_parser("stats", help="how often the questions were read, by topic")
    p.set_defaults(run=cmd_stats)

    args = parser.parse_args()
    args.vault = args.vault.expanduser().resolve()
    if not (args.vault / "CLAUDE.md").is_file():
        fail(f"not a notes vault: {args.vault}")
    args.run(Bank(args.vault), args)


if __name__ == "__main__":
    main()
