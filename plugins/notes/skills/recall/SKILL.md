---
name: recall
description: Help Jason remember the notes vault (~/Documents/Jason-storage/notes) with a weekly recall issue — about 20 open questions drawn from chosen topics, answered from memory in a local web page, where a button per question records that it was read and schedules it again at growing intervals. Use when the user runs /notes:recall, or says "溫習筆記", "複習筆記", "考我筆記", "出這週的週刊", "quiz me on my notes", "weekly recall". Not for quizzing on a code repo (repo-quiz) or for writing notes (mark-notes).
argument-hint: "[publish | stats | topics]"
---

# /recall

Retrieval practice for notes the user already understands. The user answers **before** seeing anything from the note: a summary or a hint given first turns this into rereading, which is what it exists to replace.

Talk to the user in Traditional Chinese; keep technical terms in English.

| `$ARGUMENTS` | Do |
|---|---|
| empty | Steps 1–4: publish an issue if none is waiting, then open it |
| `publish` | Steps 1–3 only. Ask nothing: this is what an unattended scheduled run uses |
| `stats` | Run `stats` and explain it in a few lines |
| `topics` | Show `_review/topics.md`, point out what is under 「未決定」, ask what to change, edit the ticks, then run `months` |

## Step 1 — Find the vault and read the state

- Vault: `~/Documents/Jason-storage/notes`. If it does not exist, ask where the clone is (in a `publish` run, stop and say so). Do not search the disk.
- Read `_review/CLAUDE.md` in the vault if present: it holds the rules for that folder.
- The script does all selection, dates and bookkeeping. Never edit `questions.json` by hand.

```bash
python "${CLAUDE_SKILL_DIR}/scripts/recall.py" --vault <vault> plan
```

- `_review/topics.md` is the checklist of topic folders and the only place that says which topics get questions. The user owns it. The script rereads it on every run and only appends folders it has never seen under 「未決定」. Never tick or untick a topic the user did not decide on.
  - Ticked: gets questions. Not ticked: no new questions, and existing ones are paused with their record kept. The deepest folder that matches a note wins.
  - "no topics selected": ask which topic folders to review. If `topics.md` does not exist, run `init <folder> [<folder> ...]`; otherwise edit the ticks.
  - An error that names a line of `topics.md`: show the user the line and ask; do not guess.
  - `undecided_topics` not empty: mention them once in the report. Leave them unticked.
- `latest_issue_pending` not empty and the mode is not `publish`: skip to Step 4 and open that issue.

## Step 2 — Prepare the questions

**Stale questions.** For each entry in `check_against_note`, read the note:

- `changed`: if question and answer still hold, run `edit <id>`. If not, write the changed fields to a JSON object and run `edit <id> <file.json>`.
- `missing`: find where the note moved and `edit` its `note` and `section`, or `retire <id>` if the content is gone.

**New questions.** Write exactly `new_questions_needed` of them (none if 0), spread over the selected topics.

- `months` in the plan gives, per month, the notes without a question and the `room` left. Read `_review/months/<YYYY-MM>.md` of a month with room and pick from its 「還沒有題目的筆記」, which lists only notes of selected topics. Prefer the basic concepts of a topic, the ones everything else in the folder builds on, over advanced techniques, command lists, logs and indexes. At most 2 questions per note in one issue.
- **Monthly limit.** A note belongs to the calendar month of its `created` date, and a question to the month of its note. The notes of one month may have at most `monthly_limit` questions (default 15); `add` refuses more, and refuses notes whose topic is not selected. Use `add --over-limit` only when the user explicitly asks for more.
- Order the JSON list so that topics alternate: unread questions are published in the order they were added.
- When a single note of a selected topic deserves no question (project document, steps, duplicate, or the user said no), add its path and a short reason in Chinese to `skipped_notes` in `config.json`, so that it is not proposed again. To leave out a whole folder, use `topics.md` instead.
- Read each chosen note in full. Question and answer come only from the note; if the note marks a claim 推論 or 未實測, the answer says so.
- `grep` the note path in `_flashcards/`: do not repeat a card that asks for a flag or a single fact. A basic concept may appear in both, because here it is explained in full sentences.
- Where two notes hold concepts that are easy to confuse (bind mount / volume, dense / sparse), ask about both in the same issue.

The goal is that the user can explain the main concepts from memory. Details are looked up in the note when needed, so never ask for them.

A good question:

- Is open, short (one sentence, two at most) and about one basic concept.
- Is one of two types:
  - `是什麼`: "X 是什麼？", optionally with "用來解決什麼問題？"
  - `差別`: "X 和 Y 有什麼差別？", for two things that are easy to confuse
- Names the concept directly. No scenario, no code to read, no predicting output, no multiple choice, no yes/no.
- Does not depend on numbers, flags, defaults, formulas, version behaviour, edge cases or pitfalls. If the answer needs one of these, the question is too detailed: ask about the concept behind it.
- Does not leak its answer, and no other question in the same issue gives it away.

The stored answer is the core idea only: 1–3 short bullets in plain words. Details stay in the note, which the issue links to.

Write a JSON list to the session scratchpad and add it. `note` is relative to the vault; `section` is the exact heading text without the `#`s.

```json
[{"note": "deploy/docker/04-storage-and-networking/01-volumes.md", "section": "1. ...",
  "type": "差別", "question": "...", "answer": "- ...\n- ..."}]
```

```bash
python "${CLAUDE_SKILL_DIR}/scripts/recall.py" --vault <vault> add <file.json>
```

## Step 3 — Publish

```bash
python "${CLAUDE_SKILL_DIR}/scripts/recall.py" --vault <vault> publish
```

This writes `_review/weekly/<date>.md` and a standalone `<date>.html` (answer boxes, a read button per question), both with the answers folded. Questions left unread in an older issue are carried over automatically. In `publish` mode stop here: report the issue path and the number of new and review questions, **without** printing any answer.

## Step 4 — Open the issue

Run this in the background, because it keeps serving until it is stopped:

```bash
python "${CLAUDE_SKILL_DIR}/scripts/recall.py" --vault <vault> serve
```

It opens the latest issue at `http://127.0.0.1:8765/`. Tell the user the address, and that double-clicking `_review/open.cmd` does the same without Claude. When the `.html` file is opened directly, the buttons do not work and typed answers stay in that browser.

How the record works:

- There is no grading. Clicking 「已讀」 adds today's date to the question's `history`; clicking again undoes it. Once per issue.
- What the user types is saved by itself to `_review/answers.json`, by question id and issue date. It never counts as a read. When the question returns, the box starts empty and the previous answer is shown inside the folded answer. Never edit this file; read it only when the user asks about their answers.
- The number of reads sets the next date: 7, 21, 56, 140 days later. The fifth read graduates the question.
- A question the user could not recall should be left unclicked: it stays due and returns in the next issue.
- Never mark questions as read on the user's behalf.

If the user pastes an answer or asks about a question, run `show <id> --answers`, open the note, and say briefly what is right, missing or wrong, with the source as `file.md:line`. This records nothing. Do not reveal the answer to a question they have not tried.

## Progress per month

`_review/months/README.md` has one line per month; `_review/months/<YYYY-MM>.md` lists that month's topics, every question with its read count and next date, and the notes without a question. The script rewrites them after every change, including the read button, so never edit them. Run `months` to refresh them after new notes were written. Topic names come from `topics.md`; a new folder shows its path until the user renames the line.

Do not commit `_review/` unless the user asks.
