---
name: explain-sql
description: Explain a SQL script (or one part of it, e.g. a JOIN condition, a window function, a temp table) step by step, using fake data that is actually run on a dev database with temp tables only, so every table shown is real output. Use when the user runs /explain-sql or asks to explain how a SQL script / statement / temp table works, or asks for fake / bigger sample records to understand it.
argument-hint: "<file.sql> [step, line or expression to focus on]"
---

# explain-sql

Explain SQL the way that worked for the SR0862 fix script: first what the script is for, then each step with
**fake data that was really run**, showing the intermediate tables and what to look at in them.

Answer in Traditional Chinese (港台用詞), concise; keep technical terms, identifiers and code in English.

## 1. Pick the depth

| Request | Do |
|---|---|
| One line / expression ("what does `h.rn = 1` do", "how does `ROW_NUMBER() OVER (...)` work") | Answer in chat only. Small example table (示意) before / after, what changes if the clause is removed or changed, and where the script uses the result. No files. |
| Whole script, or "explain in more detail" | Section 2 overview in chat. |
| "Fake records", "bigger example", "let me understand more" | Sections 3 to 5: demo SQL + explanation file. |

Always read the actual file first (the user may have moved or edited it; diff it with any version you know).

## 2. Overview of a script

1. The problem it fixes / the question it answers, in 2 to 3 lines.
2. Each step, with line numbers (`file.sql:18-48`): input, output temp table, the one idea of the step.
3. The final effect, as a formula (e.g. `Left = Left + wrong_h`, `Right = Right - wrong_h`).
4. 1 to 2 worked examples as before / after tables (mark 示意 if not run).
5. Guards and why the run order matters (backup check, run-once log, `@@ROWCOUNT` check, app pool stopped...).

## 3. Design the fake data

- One fake person / record per branch: each `CASE` result, each `action`, each join that can miss
  (`LEFT JOIN` with no row), each filter edge (`>=` / `<` boundaries, before / after a time window),
  plus 1 to 2 records that must NOT be selected (normal case, excluded policy...).
- Pair records that differ in one thing only, to show why a condition exists
  (e.g. the same leave approved before and after a job run: only one is fixed).
- Use fake ids (`D01`, `D02`...). Never real staff ids or names.
- Keep numbers small and easy to add up (24, 12, 8...). Write the expected result of each record before running.

## 4. Build and run the demo SQL

- Copy the steps from the real script **as they are**, then rename every real table / view to a `#temp` copy
  (regex on the table names; then assert no real table name is left after `FROM` / `JOIN` / `INTO` / `UPDATE`).
- Create the `#temp` tables with only the columns the script uses; `INSERT` the fake rows with a comment per record.
- Replace `GETDATE()` and other "now" values with a fixed time, and backup / log tables with temp tables.
- Leave out the update / commit part (show the would-be new values as computed columns instead),
  and add one `SELECT` per intermediate table, labelled with the step name.
- Run only on the **dev** database (never prod), with the project's existing way to run SQL; if there is none, ask.
  Pass passwords through environment variables, never print them.
- If the result differs from the expected one, find out why before writing anything (it may be a real bug in the script: tell the user).

## 5. Write the explanation

Save next to the script in `demo/`: `demo_fake_data.sql` (header: temp tables only, safe on any DB) and `demo_explained.md`:

1. Header: what was run, where, when; assumptions (fixed "now", patch time...).
2. Table of the fake records: situation, key values, expected result.
3. One section per intermediate table: the **real output** as a markdown table (trim noise such as ` 00:00:00.000`,
   bold the values that matter), then 3 to 6 bullets "怎樣看": row counts, why a record is missing,
   boundaries, the pair that differs in one thing.
4. The final table with the would-be new values, and how the key number is calculated per record.
5. "自己試": how to run it and one change to try (e.g. move a time across a boundary and see the flag change).

Numbers in the file must come from the run; anything not run is marked 示意. Do not commit.
Send the `.md` to the user, and in the reply give a summary table of the fake records and point out the one record that best shows the key idea.
