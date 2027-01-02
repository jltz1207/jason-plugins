"""Question bank, spacing schedule and weekly issue for the /notes:recall skill.

All state lives in <vault>/_review/:
  topics.md        checklist of the folders that get questions, edited by the user
  config.json      excluded files, skipped notes, issue size and mix, intervals, monthly limit
  questions.json   every question, its schedule and how each attempt went
  answers.json     what the user typed, by question and issue date
  weekly/*         one generated issue per week, named by date, as .md and .html
  all/*            every question in use on one page, as .md and .html; only the newest is kept
  months/*         generated progress pages, one per calendar month plus README.md

Standard library only. Usage: python recall.py --vault <vault> <command>
"""

import argparse
import fnmatch
import hashlib
import json
import os
import re
import sys
import threading
import webbrowser
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from all_questions import SHELVES, all_markdown, all_page
from attempts import before, kind, outdated, result_since, streak
from issue_html import SECTIONS, issue_page, state_text
from issue_md import issue_markdown
from month_pages import PROGRESS, UNDATED, month_page, note_month, overview_page, progress
from topics import TEMPLATE, TopicError, append_undecided, find, new_folders, parse
from vault_git import changed_since, fetch_main, head, newer_on_main, not_ignored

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

    def next_date(self, question, history):
        """Derive status and due date from these attempts."""
        days = self.config["review_days"]
        count = streak(history)
        if not history:
            return "active", question["created"]
        if outdated(question, history):
            return "active", question["updated"]["date"]
        if count > len(days):
            # Nothing comes after graduation; keep the date it was last due.
            return "graduated", question["due"]
        wait = days[count - 1] if count else self.config["relearn_days"]
        return "active", (date.fromisoformat(history[-1]["date"]) + timedelta(days=wait)).isoformat()

    def schedule(self, question):
        if question["status"] != "retired":
            question["status"], question["due"] = self.next_date(question, question["history"])

    def ready(self, question, history, today):
        """Was the question waiting to be asked after these attempts?"""
        status, due = self.next_date(question, history)
        return status == "active" and due <= (today + timedelta(days=DUE_WINDOW_DAYS)).isoformat()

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

    def set_practice(self, question, result, today):
        """Record a result outside the weekly issue. Returns False if it was not counted.

        Recalling a question before it is due proves little and would stretch its interval, so that does
        not count; having needed the answer does.
        """
        day = today.isoformat()
        early = result == "recalled" and not self.ready(question, before(question, day), today)
        if early and result_since(question, day) == "recalled":
            return True
        self.set_result(question, None if early else result, day, today)
        return not early

    def shelves(self, today):
        """Every question in use, by how far it is and by topic."""
        shelves = {name: {} for name in SHELVES}
        for q in sorted(self.data["questions"], key=lambda q: (self.topic_name(q["note"]), q["note"], q["id"])):
            if q["status"] == "retired" or not self.selected(q["note"]):
                continue
            history = q["history"]
            waiting = kind(q, history) == "relearn" or self.ready(q, history, today)
            shelf = "new" if not history else "review" if waiting else "done"
            shelves[shelf].setdefault(self.topic_name(q["note"]), []).append(q)
        return shelves

    def answer_day(self, question, today):
        """The date under which an answer typed on the page with every question is saved.

        A question of the latest issue shares its answer with that issue, until the day after it was recorded.
        """
        issue, day = self.latest_issue()[0], today.isoformat()
        if issue and question["id"] in self.data["issues"][issue]:
            if not any(issue <= attempt["date"] < day for attempt in question["history"]):
                return issue
        return day

    def write_all(self, today):
        """Write the page with every question and remove the older ones."""
        day = today.isoformat()
        shelves, blocked, issue = self.shelves(today), self.blocked(), self.latest_issue()[0]
        folder = self.root / "all"
        page = folder / f"all-question-{day}.html"
        write_text(page, all_page(day, shelves, blocked, issue_link=issue and f"../weekly/{issue}.html"))
        write_text(page.with_suffix(".md"), all_markdown(day, shelves, blocked))
        for path in folder.iterdir():
            # Only files this command made; anything else in the folder is the user's.
            if re.fullmatch(r"all-question-\d{4}-\d\d-\d\d\.(html|md)", path.name) and path.stem != page.stem:
                path.unlink()
        return page, {name: sum(map(len, groups.values())) for name, groups in shelves.items()}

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
        """Every note of the vault, selected or not.

        Ignored files stay on one computer, so counting them would make the month pages differ between computers.
        """
        shared = not_ignored(self.vault)
        found = []
        for folder, subfolders, files in os.walk(self.vault):
            # Skip tool folders (.git, .claude) and generated ones (_review, _flashcards).
            subfolders[:] = [d for d in subfolders if d[0] not in "._" and d != "node_modules"]
            rels = (Path(folder, name).relative_to(self.vault).as_posix() for name in files if name.endswith(".md"))
            found += [rel for rel in rels if not self.excluded(rel) and (shared is None or rel in shared)]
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
        cmd_all(bank, args)
        fail("nothing is due; add questions first")
    day = args.date.isoformat()
    issue = bank.root / "weekly" / f"{day}.md"
    if any(result_since(bank.by_id[i], day) for i in bank.data["issues"].get(day, [])):
        fail(f"issue {day} already has recorded questions")
    for part in parts.values():
        # Keep questions of one folder adjacent so confusable concepts meet each other.
        part.sort(key=lambda q: (q["note"], q["id"]))
    write_text(issue, issue_markdown(day, parts))
    write_text(issue.with_suffix(".html"), issue_page(day, parts))
    bank.data["issues"][day] = [q["id"] for part in parts.values() for q in part]
    bank.save()
    print(issue)
    print(issue.with_suffix(".html"))
    print(", ".join(f"{name}: {len(part)}" for name, part in parts.items()))
    if left_out := bank.blocked():
        print(f"not asked until checked: {', '.join(left_out)}")
    cmd_all(bank, args)


def cmd_all(bank, args):
    """Write the page with every question, replacing the previous one."""
    page, counts = bank.write_all(args.date)
    print(page.with_suffix(".md"))
    print(page)
    print("all questions: " + ", ".join(f"{name}: {count}" for name, count in counts.items()))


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
    """Serve the latest issue and the page with every question on this computer, so that they can save.

    Opening the pages changes no file; only answers and results do.
    """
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
            if self.headers.get("Host") != host or self.path not in ("/", "/all"):
                return self.reply(404, "not found")
            try:
                with lock:
                    current = Bank(bank.vault)
                    answers = current.answers()
            except SystemExit as error:
                return self.reply(500, str(error))
            day = current.latest_issue()[0]
            if self.path == "/all":
                today = date.today()
                page = all_page(
                    today.isoformat(),
                    current.shelves(today),
                    current.blocked(),
                    {q["id"]: result_since(q, today.isoformat()) for q in current.data["questions"]},
                    answers,
                    lambda q: current.answer_day(q, today),
                    issue_link="/" if day else None,
                )
                return self.reply(200, page, "text/html")
            if not day:
                return self.reply(404, "no issue published yet; /all has every question")
            parts = {name: [] for name in SECTIONS}
            for q in (current.by_id[i] for i in current.data["issues"][day]):
                parts[kind(q, before(q, day))].append(q)
            results = {q["id"]: result_since(q, day) for part in parts.values() for q in part}
            self.reply(200, issue_page(day, parts, results, answers, all_link="/all"), "text/html")

        def save_weekly(self, current, body):
            day = current.latest_issue()[0]
            if body["issue"] != day or body["id"] not in current.data["issues"][day]:
                fail("a newer issue exists; reload the page")
            question = current.by_id[body["id"]]
            if self.path == "/answer":
                current.set_answer(question, day, body["text"])
                return None
            current.set_result(question, body["result"], day, date.today())
            return {"result": body["result"], "state": state_text(question, body["result"])}

        def save_any(self, current, body):
            today = date.today()
            question = current.get(body["id"])
            if question["status"] == "retired" or not current.selected(question["note"]):
                fail("這題已停用，請重新載入")
            if self.path == "/all/answer":
                # The day the page was opened: typing may go on past midnight.
                if body["day"] not in (current.answer_day(question, today), body["issue"]):
                    fail("這頁已過時，請重新載入")
                date.fromisoformat(body["day"])
                current.set_answer(question, body["day"], body["text"])
                return None
            if body["issue"] != today.isoformat():
                fail("這頁是之前開啟的，請重新載入")
            if question["id"] in current.blocked():
                fail("待核對的題目不能記錄")
            if current.set_practice(question, body["result"], today):
                return {"result": body["result"], "state": state_text(question, body["result"])}
            until = "已畢業" if question["status"] == "graduated" else f"下次仍是 {question['due']}"
            return {"result": None, "state": f"未到期，不計算，{until}"}

        def do_POST(self):
            # Other websites cannot send this header or host without permission, so they cannot write here.
            trusted = self.headers.get("Host") == host and self.headers.get("X-Recall") == "1"
            if not trusted or self.path not in ("/read", "/answer", "/all/read", "/all/answer"):
                return self.reply(403, "forbidden")
            save = self.save_any if self.path.startswith("/all") else self.save_weekly
            try:
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if self.path.endswith("/answer"):
                    if not isinstance(body["text"], str) or len(body["text"]) > MAX_ANSWER:
                        return self.reply(400, f"an answer is text of at most {MAX_ANSWER} characters")
                elif body["result"] not in ("recalled", "peeked", None):
                    return self.reply(400, "unknown result; reload the page")
                # Reload every time: Claude may have changed the bank since the server started.
                with lock:
                    saved = save(Bank(bank.vault), body)
                if saved is None:
                    return self.reply(200, "saved")
            except (KeyError, TypeError, ValueError):
                return self.reply(400, "bad request")
            except SystemExit as error:
                return self.reply(409, str(error))
            self.reply(200, json.dumps(saved), "application/json")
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
    url += "all" if args.all else ""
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
    p = sub.add_parser("all", help="write the page with every question, replacing the previous one")
    p.set_defaults(run=cmd_all)
    p = sub.add_parser("show", help="open questions of the latest issue, or the given ids")
    p.add_argument("ids", nargs="*")
    p.add_argument("--answers", action="store_true")
    p.set_defaults(run=cmd_show)
    p = sub.add_parser("serve", help="open the questions in the browser and record answers and results")
    p.add_argument("--port", type=int, default=PORT)
    p.add_argument("--all", action="store_true", help="open the page with every question instead")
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
