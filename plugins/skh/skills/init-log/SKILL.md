---
name: init-log
description: Start work on a new support ticket (LOG/IT) from a saved user email. Create the ticket folder under Jason-storage\Logs, copy the email (and its .files folder) in, rename the Claude session to "#LOGIT<number> - <name>", ask which project(s) and branch(es) are involved, read the email and the code on those branches without switching them, find the root cause, and write README.md in a fixed template. Use when the user runs /init-log, or gives an email path and asks to open / init / start a new log ticket or check the issue a user reported.
argument-hint: "<email file path> [project branch ...]"
---

# init-log

Turn a user's support email into a ticket folder with a README.md that states the project, repo, branch, the issue,
and the root cause. Replies and README in Traditional Chinese (港台用詞); keep identifiers, table / column names,
file paths, UI labels and quoted email text as they are.

## Known projects

| Project | Repo path (as given by the user) | Default branch |
|---|---|---|
| HRESS | `C:\Users\jthlee\Documents\Jason-codespace\work\MVC-HR\HRss.Web` | ask |
| MsgBox | `C:\Repos\mbx` | `master` |
| HRMIS3 | `C:\Users\jthlee\Documents\Jason-codespace\work\MVC-HR\HRMIS.Web` | ask |
| HRAPI | `C:\Users\jthlee\Documents\Jason-codespace\work\MVC-HR\HR.API` | ask |
| HECAN | `C:\Users\jthlee\Documents\Jason-codespace\work\HecanPortal` | ask |
| SAMS | `C:\Users\jthlee\Documents\Jason-codespace\work\ProjectTemplate` | ask |
| TSMS | `C:\Users\jthlee\Documents\Jason-codespace\work\MVC-TSMS` | `master` |

If the user names a project that is not in this table, ask for its name, repo path and default branch, then add a row
here **and** in the copy of this skill in the `jason-plugins` marketplace
(`plugins/skh/skills/init-log/SKILL.md`), and tell the user both files changed (not committed).

## Rules learned from real use

| What went wrong before | So always |
|---|---|
| The repo was checked out on `master_lmc_net6`, but the ticket was for `master_net66`; later the checkout was a detached HEAD | Never assume the working tree is the branch asked for. Run `git branch --show-current` and report it. Read code with `git grep <branch> -- <path>` and `git show <branch>:<path>`. Do **not** checkout, stash or reset to read code |
| `HRss.Web`, `HRMIS.Web` and `HR.API` are sub-folders of one git repo (`MVC-HR`) | Find the git root with `git rev-parse --show-toplevel`; paths for `git show` are relative to that root. Search the shared projects too (`HR.Core`, `HR.Service`): entities, services and constants live there |
| The same value looked different in two systems | Compare by DB table / column and by the code that computes it, not by the screen label. A label can point to a different column (ESS 公積金計算日期 showed `PF_DT_EFFECTIVE`, MsgBox ORSO Calculate Date was `PF_ORSO_CAL_DATE`), and English and Chinese resource text can disagree |
| The cause was date-based (years of service counted up to "today") | Write the analysis date in the README, and say when a result depends on today's date |
| The email had no staff number, so the report email needed a placeholder | List every missing fact (staff no., record ID, date, exact error text, environment) under 待確認; do not guess them |
| Screenshots carried key facts (dates, percentages) not in the email text | Open every image in the email (`.files` folder, attachments) and copy the values that matter into the README |
| DB values were inferred from screenshots, not queried | Mark every point as 已驗證 (code read / query run) or 推論 (from screenshots or naming) |

## Steps

### 1. Create the ticket folder and copy the email

- Input: the path of a saved email (`.htm` with its `<name>.files` folder, `.msg`, `.eml`, `.pdf` ...). If the path is
  missing, ask for it.
- Folder name: from the ticket subject, `#LOGIT<number>_<subject text>`, following the existing folders, e.g.
  subject `RE: Ticket #LOG/IT/047549_SKHWC HRMIS_Enquiry on ORSO` → `#LOGIT047549_SKHWC HRMIS_Enquiry on ORSO`.
  Drop `RE:` / `FW:` / `Ticket`, remove `/` from the LOG number, and replace characters Windows does not allow
  (`\ / : * ? " < > |`) with a space. If there is no LOG number, use the subject alone (e.g. `Enquiry on ... (#016099)`).
- Parent: `C:\Users\jthlee\Documents\Jason-storage\Logs`. If the folder already exists, use it and do not overwrite
  files in it; tell the user.
- **Copy** (not move) the email file into the folder; for `.htm` also copy its `.files` folder. Keep file names.

#### Rename the session

Right after the copy, before asking about projects, rename the current Claude session to `#LOGIT<number> - <name>`,
based on the email name (file name or subject):

- LOG number: `#LOGIT<number>`. Keep the `#`, drop the `/`.
- Name: a short form of the subject: system + what the issue is, in a few words. Drop `RE:` / `FW:` / `Ticket`,
  `assigned to you` and the ticket system's category (`Application - Enquiry -`). Keep the subject's own language and
  terms; do not add facts that are not in it.
- No LOG number: use the name alone; do not make up a number.
- If the title already starts with this LOG number, leave it: the user may have named it.

| Email name | Session title |
|---|---|
| `RE Ticket #LOGIT047851 Application - Enquiry - SAMS - 無法執行transfer SAMS 功能 assigned to you` | `#LOGIT047851 - SAMS transfer 功能 issue` |
| `#LOGIT047857_SKHWC HRMIS_AL結餘問題` | `#LOGIT047857 - HRMIS AL結餘問題` |
| `#LOGIT047549_SKHWC HRMIS_Enquiry on ORSO` | `#LOGIT047549 - SKHWC HRMIS ORSO enquiry` |

How: in the desktop app, call `mcp__ccd_session_mgmt__set_session_title` with `session_id: "self"` and the title (load it
with ToolSearch if it is deferred). If the tool is not available (e.g. the CLI), give the user the line to run:
`/rename <title>`. If the rename fails or is declined, say so and continue; do not retry.

### 2. Ask the project(s) and branch(es)

Read the email first, so the question can suggest an answer (e.g. a subject with `HRMIS` and an ESS screenshot →
HRESS + MsgBox). Then ask in one short message, listing the known projects, e.g.:

> 這張 ticket 涉及哪些 project 和 branch？我估計是 HRESS（branch ?）和 MsgBox（master）。

Skip the question for what `$ARGUMENTS` already gives. Do not read code before the branches are known.

### 3. Analyse the issue

For each project and branch:

1. Report `git branch --show-current` and whether that branch exists (`git branch -a`); if it does not, ask.
2. From the email, write down: who (staff no. / name / unit), what screen, what the user sees, what they expect,
   which other system shows the "correct" value.
3. Find the screen in code (search the UI label in views and `.resx`, then the view model / controller / service /
   stored procedure). Follow the value down to the DB table and column.
4. For a "system A vs system B" issue, find the same logic in both systems and compare: source columns, conditions,
   date used, rounding, filters (current flag, effective dates, company).
5. Check the facts against the email values (e.g. 0 years from 2026-09-01 → 0%; 31 years from 1995-10-01 → 10%).
6. If a DB query would prove the cause, write it as a read-only `.sql` file in the ticket folder (`SELECT` only) and
   say it was not run unless it was.

Do not change code in this skill. A fix comes after the user agrees.

### 4. Write README.md

Write `README.md` in the ticket folder with the template below. If a README.md already exists, update its sections
instead of overwriting the user's text. Code references are `file:line` on the named branch. Keep it short: tables and
bullets, no long paragraphs.

### 5. Report to the user

In the reply (Traditional Chinese, concise):

- Folder created and files copied (full path), and the new session title (or the `/rename` line if it was not renamed).
- Root cause in 2-3 sentences, with the deciding values.
- Key `file:line` references.
- 待確認 items and anything 推論 (not verified).
- Branch state warnings (checkout not on the asked branch, detached HEAD, uncommitted changes).
- Suggested next steps the user may want: `/skh:email-report`, a fix, `/skh:gen-test`,
  `/skh:release-notes`.

## README template

```markdown
# <LOG number, e.g. LOG/IT/047549> <subject>

| 項目 | 內容 |
|---|---|
| LOG | #LOG/IT/<number> |
| 機構 / 系統 | <e.g. SKHWC / HRMIS> |
| 報告人 | <name, role, if given> |
| 涉及員工 | <staff no. / name, or 待確認> |
| 分析日期 | <YYYY-MM-DD> |
| 狀態 | 分析中 / 已找到原因 / 已修正 / 已回覆 |

## Project 與 branch

| Project | Repo | Branch（分析用） | 本地 checkout | 備註 |
|---|---|---|---|---|
| <HRESS> | <path> | <master_net66> | <current branch> | <e.g. 用 git show 讀，沒有切換> |

## 用戶報告的問題

- 原文重點：<one or two lines quoted from the email>
- 畫面：<screen / menu path>
- 目前顯示：<value>
- 預期：<value, and where it comes from>
- 附件：<image / file names and what each shows>

## 分析

### <System A, e.g. HRESS>
- 程式：`<file>:<line>` — <what it does>
- 資料來源：`<TABLE>.<COLUMN>`

### <System B, e.g. MsgBox>
- 程式：`<file>:<line>` — <what it does>
- 資料來源：`<TABLE>.<COLUMN>`

### 差異

| | <System A> | <System B> |
|---|---|---|
| <field / logic> | <...> | <...> |
| 結果 | <wrong value> | <correct value> |

## Root cause

<2-3 sentences: data state → logic → visible symptom. Say if the data is correct and the code is wrong, or the reverse.>

## 驗證狀態

- 已驗證：<code read on branch X; query run on DB Y>
- 推論：<from screenshots / naming, not queried>

## 待確認

- [ ] <missing fact or question for the user / HR>

## 建議修正

- <short description, `file:line`; or "資料修正" with the record to change>

## 跟進

- [ ] 回覆用戶（email report）
- [ ] 修正 code / 資料
- [ ] 測試（test cases）
- [ ] Commit：<hash / branch>
- [ ] Release notes
```

Remove template lines that do not apply (e.g. 差異 table when only one system is involved).
