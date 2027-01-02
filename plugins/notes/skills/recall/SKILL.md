---
name: recall
description: Help Jason remember the notes vault (~/Documents/Jason-storage/notes) with a weekly recall issue — about 20 open questions, mostly new ones, drawn from chosen topics, answered from memory in a local web page, where two buttons per question record whether it was recalled or needed the answer, and schedule it again. Use when the user runs /notes:recall, or says "溫習筆記", "複習筆記", "考我筆記", "出這週的週刊", "quiz me on my notes", "weekly recall". Not for quizzing on a code repo (repo-quiz) or for writing notes (mark-notes).
argument-hint: "[publish | all | stats | topics]"
---

# /recall

Retrieval practice for notes the user already understands. The user answers **before** seeing anything from the note: a summary or a hint given first turns this into rereading, which is what it exists to replace.

Talk to the user in Traditional Chinese; keep technical terms in English.

| `$ARGUMENTS` | Do |
|---|---|
| empty | Steps 1–4: publish an issue if none is waiting, refresh the page with every question, then open the issue |
| `publish` | Steps 1–3 only. Ask nothing: this is what an unattended scheduled run uses |
| `all` | Run `all`, then `serve --all` (Step 4) to open the page with every question |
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

**Check against the notes first.** A note can be corrected after its question was written, in the same note or in another one. `publish` leaves out every question in `blocked`, so nothing outdated is asked, but only this check clears them.

```bash
python "${CLAUDE_SKILL_DIR}/scripts/recall.py" --vault <vault> check
```

It fetches the remote main branch (the checkout is not touched) and prints:

1. `blocked`: question id and reason.
   - `note changed`: read the note. If question and answer still hold, run `edit <id>`. If not, write the changed fields to a JSON object and run `edit <id> <file.json>`; add `--answer-changed` when the old answer was wrong or misses something essential, so that the user, who learned the old one, sees it again at once.
   - `note missing`: find where the note moved and `edit` its `note` and `section`, or `retire <id>` if the content is gone.
   - `note is newer on main`: leave it blocked and tell the user to merge main. Never merge or switch branches yourself.
   - `on hold`: waits for the user's decision. Once they decided, `edit <id>` releases it.
2. `changed_notes`: notes added or changed since `last_check`, by topic, with `questions_by_topic`. For each, see what changed (`git diff <last_check commit> -- <note>`) and compare it with the questions of that topic, and of other topics the note talks about. Words such as 更正, 修正, 舊筆記, 和…的差異 mark a correction, but a plain new measurement can contradict an old note too.
   - The newer note only makes the answer more precise: update the answer as above.
   - The two notes contradict each other: run `hold <id> "<old note:line> vs <new note:line>: <what differs>"` and report it. Which one is right is the user's decision.
   - `last_check` is null or its commit is unknown: every note is listed. Compare at least the notes that mark corrections and those on the concepts asked.
3. Run `check --done` only after all `changed_notes` were compared. If you stopped early, do not run it, and say so.

Only the question bank is changed here, never a note. Report the questions updated, on hold and blocked, by id and note, without their answers.

**New questions.** Write up to `new_questions_needed` of them (none if 0), spread over the selected topics; fewer when the months with notes left have no room.

- `months` in the plan gives, per month, the notes without a question and the `room` left. Read `_review/months/<YYYY-MM>.md` of a month with room and pick from its 「還沒有題目的筆記」, which lists only notes of selected topics. Prefer the basic concepts of a topic, the ones everything else in the folder builds on, over advanced techniques, command lists, logs and indexes. At most 2 questions per note in one issue.
- **Monthly limit.** A note belongs to the calendar month of its `created` date, and a question to the month of its note. The notes of one month may have at most `monthly_limit` questions (default 15); `add` refuses more, and refuses notes whose topic is not selected. Use `add --over-limit` only when the user explicitly asks for more.
- Order the JSON list so that topics alternate: new questions are published in the order they were added.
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

This writes `_review/weekly/<date>.md` and a standalone `<date>.html` (answer boxes, two buttons per question), both with the answers folded. In `publish` mode stop here: report the issue path and the number of questions per part, which the command prints, **without** printing any answer.

An issue has three parts. The sizes are in `config.json`:

- `new`, the main part: 14 places (`new_per_issue`).
- `review`, recalled last time and due again: the other 6 of `issue_size` 20. When one of these two has too few questions, the other fills its places.
- `relearn`, needed the answer last time: on top of the 20, at most 10 (`relearn_limit`).

Questions left open in an older issue keep their part and come first.

`publish` also replaces the page with every question, `_review/all/all-question-<date>.md` and `.html`: one pair, always the newest. It sorts all questions in use by topic into three classes:

- 新題 `new`: never done.
- 複習 `review`: due (within 2 days), or the answer was needed last time.
- 已完成 `done`: done and not due yet, or graduated.

Questions of unticked topics and retired ones are left out. Blocked ones are marked 待核對 and have no buttons.

## Step 4 — Open the issue

When this run did not publish, refresh the page with every question first, so that every call of the skill updates it:

```bash
python "${CLAUDE_SKILL_DIR}/scripts/recall.py" --vault <vault> all
```

Run this in the background, because it keeps serving until it is stopped:

```bash
python "${CLAUDE_SKILL_DIR}/scripts/recall.py" --vault <vault> serve
```

It opens the latest issue at `http://127.0.0.1:8765/`; the page with every question is at `/all`, drawn from the current state, and the two link to each other. `serve --all` opens that one. Tell the user both addresses, and that double-clicking `_review/open.cmd` does the same without Claude. When the `.html` file is opened directly, the buttons do not work and typed answers stay in that browser.

How the record works:

- There is no grading. The user clicks 「想得起來」 (answered without looking; checking the answer afterwards is fine) or 「先看了答案」 (needed the answer). This adds `recalled` or `peeked` to the question's `history`, once per issue. Clicking the same button again undoes it; the other button replaces it.
- What the user types is saved by itself to `_review/answers.json`, by question id and issue date. It never counts as a result. When the question returns, the box starts empty and the previous answer is shown inside the folded answer. Never edit this file; read it only when the user asks about their answers.
- `peeked`: returns after 7 days (`relearn_days`), until it is recalled.
- `recalled` 1, 2, 3 times in a row: returns after 30, 90, 180 days (`review_days`). The fourth time graduates it. A `peeked` in between starts the row again.
- On the page with every question the same record is used, once per question per day, so a question done there is not asked again as new and also counts for the current issue. One rule differs: 「想得起來」 on a question that is not due yet is not counted, because recalling it early proves little and would stretch the interval. 「先看了答案」 always counts.
- Neither button: the user had no time. The question returns in the next issue.
- Dates are derived from `history` on every run, so a changed interval also applies to old questions. An entry without `result` comes from an older version and counts as recalled.
- Never click for the user.

If the user pastes an answer or asks about a question, run `show <id> --answers`, open the note, and say briefly what is right, missing or wrong, with the source as `file.md:line`. This records nothing. Do not reveal the answer to a question they have not tried.

## Progress per month

`_review/months/README.md` has one line per month; `_review/months/<YYYY-MM>.md` lists that month's topics, every question with its number of attempts and next date, and the notes without a question. The script rewrites them after every change, including the two buttons, so never edit them. Run `months` to refresh them after new notes were written. Topic names come from `topics.md`; a new folder shows its path until the user renames the line.

Do not commit `_review/` unless the user asks.
