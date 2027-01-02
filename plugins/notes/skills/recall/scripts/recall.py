"""Question bank, spacing schedule and weekly issue for the /notes:recall skill.

All state lives in <vault>/_review/:
  topics.md        checklist of the folders that get questions, edited by the user
  config.json      excluded files, skipped notes, issue size and mix, intervals, monthly limit
  questions.json   every question, its schedule and how each attempt went
  answers.json     what the user typed, by question and issue date
  weekly/*         one generated issue per week, named by date, as .md and .html
  months/*         generated progress pages, one per calendar month plus README.md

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

from attempts import before, kind, outdated, result_since, streak
from issue_html import SECTIONS, issue_page, state_text
from month_pages import PROGRESS, UNDATED, month_page, note_month, overview_page, progress
from topics import TEMPLATE, TopicError, append_undecided, find, new_folders, parse
from vault_git import changed_since, fetch_main, head, newer_on_main

# A weekly session drifts by a day or two; do not push a question back a whole week for that.
DUE_WINDOW_DAYS = 2
PORT = 8765
MAX_ANSWER = 20_000
REQUIRED = ("note", "section", "type", "question", "answer")

DEFAULT_CONFIG = {
    "exclude": ["README.md", "CLAUDE.md", "CONTRIBUTING.md", "progress.md", "gap-analysis.md"],
    # New plus review questions of one issue. New ones get `new_per_issue` places, reviews the rest;
    # when one side has too few, the other fills its places.
    "issue_size": 20,
    "new_per_issue": 14,
    # Questions whose answer was needed last time come on top of issue_size, at most this many.
    "relearn_limit": 10,
    "relearn_days": 7,
    # Days until a question returns after it was recalled 1, 2, 3 times in a row.
    # Recalling it once more graduates it.
    "review_days": [30, 90, 180],
    # Most questions the notes of one calendar month may have.
    "monthly_limit": 15,
    # Path pattern -> why these notes get no question, although their topic is selected.
    "skipped_notes": {},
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


class Bank:
    def __init__(self, vault):
        self.vault = vault
        self.root = vault / "_review"
        self.config = {**DEFAULT_CONFIG, **read_json(self.root / "config.json", {})}
        self.data = read_json(self.root / "questions.json", {"questions": [], "issues": {}})
        self.topics_path = self.root / "topics.md"
        text = self.topics_path.read_text(encoding="utf-8") if self.topics_path.exists() else ""
        try:
            self.topics = parse(text, vault)
        except TopicError as error:
            fail(error)
        self.by_id = {q["id"]: q for q in self.data["questions"]}
        # The attempts are the record; dates follow from them, so a changed interval applies at once.
        for question in self.data["questions"]:
            self.schedule(question)

    def answers(self):
        try:
            return read_json(self.root / "answers.json", {})
        except ValueError as error:
            fail(f"answers.json is not valid JSON: {error}")

    def set_answer(self, question, day, text):
        """Keep the text typed for this question in the issue of `day`; an empty text removes it."""
        answers = self.answers()
        mine = answers.pop(question["id"], {})
        mine.pop(day, None)
        if text.strip():
            mine[day] = text
        if mine:
            answers[question["id"]] = dict(sorted(mine.items()))
        write_json(self.root / "answers.json", dict(sorted(answers.items())))

    def save(self):
        write_json(self.root / "questions.json", self.data)
        self.write_months()

    def skip_reason(self, rel):
        topic = find(self.topics, rel)
        if not topic or not topic.decided:
            return "主題未決定"
        if not topic.selected:
            return "主題未選"
        return next((why for p, why in self.config["skipped_notes"].items() if fnmatch.fnmatch(rel, p)), None)

    def excluded(self, rel):
        return any(
            fnmatch.fnmatch(rel.rsplit("/", 1)[-1], p) or fnmatch.fnmatch(rel, p) for p in self.config["exclude"]
        )

    def questions_by_month(self):
        months = {}
        for q in self.data["questions"]:
            if q["status"] != "retired":
                months.setdefault(q["month"], []).append(q)
        return months

    def month_room(self, month):
        """How many more questions the notes of this month may have. Undated notes have no limit."""
        if month == UNDATED:
            return self.config["issue_size"]
        return max(0, self.config["monthly_limit"] - len(self.questions_by_month().get(month, [])))

    def write_months(self):
        notes = {}
        everything = self.notes()
        self.offer_new_folders(everything)
        for rel in everything:
            notes.setdefault(note_month(self.vault / rel), []).append(rel)
        undated = len(notes.pop(UNDATED, []))
        questions = self.questions_by_month()
        questions.pop(UNDATED, None)
        paused = {q["id"] for q in self.data["questions"] if not self.selected(q["note"])}
        blocked = self.blocked()
        issued = {i for ids in self.data["issues"].values() for i in ids}
        limit = self.config["monthly_limit"]
        months = {m: (sorted(notes.get(m, [])), questions.get(m, [])) for m in {*notes, *questions}}
        pages = {"README.md": overview_page(months, undated, limit)}
        for month, (rels, asked) in months.items():
            skipped = {rel: why for rel in rels if (why := self.skip_reason(rel))}
            pages[f"{month}.md"] = month_page(
                month, rels, asked, skipped, self.topic_name, limit, issued, paused, blocked
            )
        folder = self.root / "months"
        for name, text in pages.items():
            path = folder / name
            if not path.exists() or path.read_text(encoding="utf-8") != text:
                write_text(path, text)
        for path in folder.glob("[0-9][0-9][0-9][0-9]-[0-9][0-9].md"):
            if path.name not in pages:
                path.unlink()

    def get(self, question_id):
        if question_id not in self.by_id:
            fail(f"unknown question id: {question_id}")
        return self.by_id[question_id]

    def due(self, today):
        limit = (today + timedelta(days=DUE_WINDOW_DAYS)).isoformat()
        active = [q for q in self.data["questions"] if q["status"] == "active" and self.selected(q["note"])]
        # The longest waiting first, which also puts questions left open in an earlier issue in front.
        return sorted((q for q in active if q["due"] <= limit), key=lambda q: (q["due"], q["id"]))

    def blocked(self):
        """Map the id of each question that must not be asked until somebody checked it to the reason."""
        newer = newer_on_main(self.vault)
        reasons = {}
        for q in self.data["questions"]:
            if q["status"] == "retired" or not self.selected(q["note"]):
                continue
            state = self.note_state(q)
            if "hold" in q:
                reasons[q["id"]] = f"on hold: {q['hold']}"
            elif q["note"] in newer:
                reasons[q["id"]] = "note is newer on main"
            elif state != "ok":
                reasons[q["id"]] = f"note {state}"
        return reasons

    def select(self, today):
        """The questions of the next issue, by part."""
        parts = {name: [] for name in SECTIONS}
        blocked = self.blocked()
        for q in self.due(today):
            if q["id"] not in blocked:
                parts[kind(q, q["history"])].append(q)
        size = self.config["issue_size"]
        reviews = min(len(parts["review"]), size - min(len(parts["new"]), self.config["new_per_issue"], size))
        return {
            "new": parts["new"][: size - reviews],
            "review": parts["review"][:reviews],
            "relearn": parts["relearn"][: self.config["relearn_limit"]],
        }

    def schedule(self, question):
        """Derive status and due date from the attempts."""
        if question["status"] == "retired":
            return
        history, days = question["history"], self.config["review_days"]
        count = streak(history)
        question["status"] = "graduated" if count > len(days) else "active"
        if not history:
            question["due"] = question["created"]
        elif outdated(question, history):
            question["status"], question["due"] = "active", question["updated"]["date"]
        elif count <= len(days):
            wait = days[count - 1] if count else self.config["relearn_days"]
            question["due"] = (date.fromisoformat(history[-1]["date"]) + timedelta(days=wait)).isoformat()

    def set_result(self, question, result, issue_day, today):
        """Record how a question went ("recalled" or "peeked"), or None to undo; once per issue.

        Does not refresh the month pages: scanning the vault would delay the button.
        """
        if question["status"] == "retired":
            fail(f"{question['id']} is retired")
        current = result_since(question, issue_day)
        if result == current:
            return
        # Correcting a wrong click must not move the date of the attempt.
        day = question["history"].pop()["date"] if current else today.isoformat()
        if result:
            question["history"].append({"date": day, "result": result})
            if "updated" in question:
                # The page showed the new answer.
                seen = len(question["history"]) - 1
                question["updated"]["attempts"] = min(question["updated"]["attempts"], seen)
        self.schedule(question)
        write_json(self.root / "questions.json", self.data)

    def note_state(self, question):
        path = self.vault / question["note"]
        if not path.is_file():
            return "missing"
        return "ok" if note_hash(path) == question["note_hash"] else "changed"

    def selected(self, rel):
        topic = find(self.topics, rel)
        return bool(topic and topic.selected)

    def topic_name(self, rel):
        topic = find(self.topics, rel)
        return topic.name if topic else "其他"

    def notes(self):
        """Every note of the vault, selected or not."""
        found = []
        for folder, subfolders, files in os.walk(self.vault):
            # Skip tool folders (.git, .claude) and generated ones (_review, _flashcards).
            subfolders[:] = [d for d in subfolders if d[0] not in "._" and d != "node_modules"]
            rels = (Path(folder, name).relative_to(self.vault).as_posix() for name in files if name.endswith(".md"))
            found += [rel for rel in rels if not self.excluded(rel)]
        return sorted(found)

    def offer_new_folders(self, notes):
        folders = new_folders(self.topics, notes)
        if folders and self.topics_path.exists():
            text = append_undecided(self.topics_path.read_text(encoding="utf-8"), folders)
            self.topics = parse(text, self.vault)
            write_text(self.topics_path, text)

    def latest_issue(self):
        """Return (date, ids without a result yet) of the newest issue, or (None, [])."""
        if not self.data["issues"]:
            return None, []
        day = max(self.data["issues"])
        pending = [
            i
            for i in self.data["issues"][day]
            if self.by_id[i]["status"] == "active"
            and not result_since(self.by_id[i], day)
        ]
        return day, pending


def cmd_init(bank, args):
    if bank.topics_path.exists():
        fail(f"{bank.topics_path} already exists; edit it instead")
    lines = []
    for folder in (folder.strip("/") for folder in args.topics):
        if not (bank.vault / folder).is_dir():
            fail(f"topic folder not found: {folder}")
        lines.append(f"- [x] {folder} — `{folder}`\n")
    write_text(bank.topics_path, TEMPLATE.replace("## 已決定\n", "## 已決定\n\n" + "".join(lines)))
    bank = Bank(bank.vault)
    if not (bank.root / "config.json").exists():
        write_json(bank.root / "config.json", DEFAULT_CONFIG)
    bank.save()
    print(f"created {bank.topics_path}")


def cmd_plan(bank, args):
    bank.write_months()
    if not any(topic.selected for topic in bank.topics.values()):
        fail("no topics selected; run init first, or tick topics in _review/topics.md")
    parts = bank.select(args.date)
    selected = [q for part in parts.values() for q in part]
    # New questions are the main part, so a shortage of them counts even when reviews fill the issue.
    short = max(
        bank.config["new_per_issue"] - len(parts["new"]),
        bank.config["issue_size"] - len(parts["new"]) - len(parts["review"]),
        0,
    )
    counts = {}
    for q in bank.data["questions"]:
        if q["status"] == "retired":
            continue
        counts[q["note"]] = counts.get(q["note"], 0) + 1
    months = {}
    for rel in bank.notes():
        if rel not in counts and not bank.skip_reason(rel):
            month = note_month(bank.vault / rel)
            months.setdefault(month, {"room": bank.month_room(month), "notes_without_question": 0})
            months[month]["notes_without_question"] += 1
    day, pending = bank.latest_issue()
    result = {
        "date": args.date.isoformat(),
        "latest_issue": day,
        "latest_issue_pending": pending,
        "selected": [q["id"] for q in selected],
        "parts": {name: len(part) for name, part in parts.items()},
        "new_questions_needed": short,
        "blocked": bank.blocked(),
        "undecided_topics": [t.folder for t in bank.topics.values() if not t.decided],
        "months": dict(sorted(months.items(), reverse=True)),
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
    if not bank.selected(item["note"]):
        fail(f"topic not selected in topics.md: {item['note']}")


def cmd_add(bank, args):
    items = json.loads(Path(args.file).read_text(encoding="utf-8"))
    asked = {q["question"] for q in bank.data["questions"]}
    for item in items:
        validate(bank, item)
        if item["question"] in asked:
            fail(f"duplicate question: {item['question']}")
        asked.add(item["question"])
        item["month"] = note_month(bank.vault / item["note"])
    if not args.over_limit:
        for month in sorted({item["month"] for item in items} - {UNDATED}):
            count, room = sum(item["month"] == month for item in items), bank.month_room(month)
            if count > room:
                fail(f"{month} has room for {room} more questions, not {count} (monthly_limit); nothing was added")
    number = max((int(q["id"][1:]) for q in bank.data["questions"]), default=0)
    for item in items:
        number += 1
        question = {
            "id": f"q{number:04d}",
            **{k: item[k] for k in REQUIRED},
            "month": item["month"],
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
    """Record that a question was checked against its note, with any changes; its history is kept.

    With --answer-changed, a question the user already did comes back at once, because they remember the old answer.
    """
    question = bank.get(args.id)
    changes = json.loads(Path(args.file).read_text(encoding="utf-8")) if args.file else {}
    unknown = set(changes) - set(REQUIRED)
    if unknown:
        fail(f"cannot edit: {', '.join(sorted(unknown))}")
    updated = {**question, **changes}
    validate(bank, updated)
    updated["note_hash"] = note_hash(bank.vault / updated["note"])
    updated["month"] = note_month(bank.vault / updated["note"])
    question.update(updated)
    question.pop("hold", None)
    if args.answer_changed and question["history"]:
        question["updated"] = {"date": args.date.isoformat(), "attempts": len(question["history"])}
    bank.schedule(question)
    bank.save()
    print(f"{args.id} now matches {question['note']}")


def cmd_hold(bank, args):
    """Stop asking a question until `edit` confirms it, e.g. because two notes contradict each other."""
    bank.get(args.id)["hold"] = args.reason
    bank.save()
    print(f"{args.id} on hold: {args.reason}")


def cmd_check(bank, args):
    """List what may have made questions outdated: changed notes, newer versions on main, newer notes."""
    if args.done:
        bank.data["checked"] = {"date": args.date.isoformat(), "commit": head(bank.vault)}
        bank.save()
        print(f"all questions checked against the notes of {bank.data['checked']['commit'][:7] or 'today'}")
        return
    fetched = fetch_main(bank.vault)
    checked = bank.data.get("checked", {})
    changed = changed_since(bank.vault, checked["commit"]) if checked.get("commit") else None
    topics = {}
    for q in bank.data["questions"]:
        if q["status"] != "retired" and bank.selected(q["note"]):
            topics.setdefault(bank.topic_name(q["note"]), []).append(q["id"])
    notes = {}
    for rel in bank.notes() if changed is None else sorted(changed.intersection(bank.notes())):
        notes.setdefault(bank.topic_name(rel), []).append(rel)
    result = {
        "main_fetched": fetched,
        "blocked": bank.blocked(),
        "last_check": checked or None,
        # Without a usable last check every note counts as changed.
        "changed_notes": notes,
        "questions_by_topic": {topic: ids for topic, ids in topics.items() if topic in notes},
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))


def cmd_retire(bank, args):
    bank.get(args.id)["status"] = "retired"
    bank.save()
    print(f"{args.id} retired")


def cmd_publish(bank, args):
    parts = bank.select(args.date)
    if not any(parts.values()):
        fail("nothing is due; add questions first")
    day = args.date.isoformat()
    issue = bank.root / "weekly" / f"{day}.md"
    if any(result_since(bank.by_id[i], day) for i in bank.data["issues"].get(day, [])):
        fail(f"issue {day} already has recorded questions")
    for part in parts.values():
        # Keep questions of one folder adjacent so confusable concepts meet each other.
        part.sort(key=lambda q: (q["note"], q["id"]))
    selected = [q for part in parts.values() for q in part]
    lines = [
        f"# 回想週刊 {day}",
        "",
        f"共 {len(selected)} 題。先憑記憶寫下或說出答案，再展開對照；"
        "用 `_review/open.cmd` 開啟網頁版，按「想得起來」或「先看了答案」才會記錄進度。",
    ]
    number = 0
    for name, part in parts.items():
        if part:
            lines += ["", "---", f"## {SECTIONS[name]}（{len(part)} 題）"]
        for index, q in enumerate(part):
            number += 1
            # Obsidian and GitHub both need %20 for spaces in a link target.
            target = "../../" + q["note"].replace(" ", "%20")
            lines += [
                "",
                *(["---"] if index else []),
                f"### {number}. {q['type']}",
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
    write_text(issue.with_suffix(".html"), issue_page(day, parts))
    bank.data["issues"][day] = [q["id"] for q in selected]
    bank.save()
    print(issue)
    print(issue.with_suffix(".html"))
    print(", ".join(f"{name}: {len(part)}" for name, part in parts.items()))
    if left_out := bank.blocked():
        print(f"not asked until checked: {', '.join(left_out)}")


def cmd_months(bank, args):
    """Refresh the month pages, e.g. after new notes were written."""
    bank.write_months()
    print(bank.root / "months" / "README.md")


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
        print("no open questions")


def cmd_serve(bank, args):
    """Serve the latest issue on this computer, so that it can save answers and results."""
    bank.write_months()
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
            try:
                with lock:
                    current = Bank(bank.vault)
                    answers = current.answers()
            except SystemExit as error:
                return self.reply(500, str(error))
            day = current.latest_issue()[0]
            if not day:
                return self.reply(404, "no issue published yet")
            parts = {name: [] for name in SECTIONS}
            for q in (current.by_id[i] for i in current.data["issues"][day]):
                parts[kind(q, before(q, day))].append(q)
            results = {q["id"]: result_since(q, day) for part in parts.values() for q in part}
            self.reply(200, issue_page(day, parts, results, answers), "text/html")

        def do_POST(self):
            # Other websites cannot send this header or host without permission, so they cannot write here.
            trusted = self.headers.get("Host") == host and self.headers.get("X-Recall") == "1"
            if not trusted or self.path not in ("/read", "/answer"):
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
                    if self.path == "/answer":
                        if not isinstance(body["text"], str) or len(body["text"]) > MAX_ANSWER:
                            return self.reply(400, f"an answer is text of at most {MAX_ANSWER} characters")
                        current.set_answer(question, day, body["text"])
                        return self.reply(200, "saved")
                    if body["result"] not in ("recalled", "peeked", None):
                        return self.reply(400, "unknown result; reload the page")
                    current.set_result(question, body["result"], day, date.today())
            except (KeyError, TypeError, ValueError):
                return self.reply(400, "bad request")
            except SystemExit as error:
                return self.reply(409, str(error))
            state = state_text(question, body["result"])
            self.reply(200, json.dumps({"result": body["result"], "state": state}), "application/json")
            with lock:
                Bank(bank.vault).write_months()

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
    for topic in sorted({bank.topic_name(q["note"]) for q in questions}):
        mine = [q for q in questions if bank.topic_name(q["note"]) == topic]
        total, *counts = progress(mine)
        print(f"{topic}: {total} questions, " + ", ".join(f"{n}: {c}" for n, c in zip(PROGRESS, counts) if c))


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--vault", type=Path, required=True)
    parser.add_argument("--date", type=date.fromisoformat, default=date.today(), help="override today (testing)")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("init", help="create _review/topics.md with these folders selected")
    p.add_argument("topics", nargs="+")
    p.set_defaults(run=cmd_init)
    p = sub.add_parser("plan", help="what is due, how many new questions are needed, candidate notes")
    p.set_defaults(run=cmd_plan)
    p = sub.add_parser("add", help="add questions from a JSON list")
    p.add_argument("file")
    p.add_argument("--over-limit", action="store_true", help="ignore monthly_limit")
    p.set_defaults(run=cmd_add)
    p = sub.add_parser("edit", help="mark a question as re-checked, optionally changing fields from a JSON object")
    p.add_argument("id")
    p.add_argument("file", nargs="?")
    p.add_argument("--answer-changed", action="store_true", help="the old answer was wrong; ask again soon")
    p.set_defaults(run=cmd_edit)
    p = sub.add_parser("check", help="list notes and questions to compare, because notes changed since the last check")
    p.add_argument("--done", action="store_true", help="record that everything up to now was compared")
    p.set_defaults(run=cmd_check)
    p = sub.add_parser("hold", help="do not ask a question until edit confirms it")
    p.add_argument("id")
    p.add_argument("reason")
    p.set_defaults(run=cmd_hold)
    p = sub.add_parser("retire", help="stop asking a question")
    p.add_argument("id")
    p.set_defaults(run=cmd_retire)
    p = sub.add_parser("publish", help="write the issue for today")
    p.set_defaults(run=cmd_publish)
    p = sub.add_parser("months", help="refresh the progress page of each month")
    p.set_defaults(run=cmd_months)
    p = sub.add_parser("show", help="open questions of the latest issue, or the given ids")
    p.add_argument("ids", nargs="*")
    p.add_argument("--answers", action="store_true")
    p.set_defaults(run=cmd_show)
    p = sub.add_parser("serve", help="open the latest issue in the browser and record answers and results")
    p.add_argument("--port", type=int, default=PORT)
    p.add_argument("--no-open", action="store_true", help="do not open the browser")
    p.set_defaults(run=cmd_serve)
    p = sub.add_parser("stats", help="how many questions are new, reviewed, to relearn or graduated, by topic")
    p.set_defaults(run=cmd_stats)

    args = parser.parse_args()
    args.vault = args.vault.expanduser().resolve()
    if not (args.vault / "CLAUDE.md").is_file():
        fail(f"not a notes vault: {args.vault}")
    args.run(Bank(args.vault), args)


if __name__ == "__main__":
    main()
