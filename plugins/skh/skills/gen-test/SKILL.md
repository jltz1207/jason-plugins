---
name: gen-test
description: Write detailed, click-by-click manual test cases after a bug fix or new feature, for a tester who knows nothing about the system or the bug. Covers what changed, which environment, whether DEV data is enough (checked with read-only SQL), how to create missing data through the UI, exact inputs, expected numbers before and after the fix, and troubleshooting. Use when the user runs /gen-test, or asks how to test a fix or new code, for test cases / test steps / UAT steps, or whether there is enough data to test.
argument-hint: "[ticket folder | branch | commit] [focus]"
---

# gen-test

Write test cases that a person who has **never seen the system or the bug** can follow from login to pass / fail
without asking anything. Test document and replies in Traditional Chinese (港台用詞); keep identifiers, code and
exact UI labels as they are.

## Rules learned from real use

In earlier fixes the first answer to "how can I test" was too thin, and the user had to ask again for each missing
piece. Give all of these in the **first** answer:

| The user had to ask | So always |
|---|---|
| "run the SQL, to find if the data is enough to test" | Run the data check yourself (step 3). Never hand over SQL that was not run and leave the user to find out there is no data. |
| "如何標記缺席" | Never write only "mark X as absent". Give menu path, page, search values, button label, what the screen shows after. |
| "如何下載報表" | Never write only "export the report". Give menu path, search text, which link to click (and which not), every parameter, the download button. |
| "我用系統改" (chose the UI over SQL) | Create test data through the UI by default. Offer SQL only as an alternative, shown first and never run without a yes. |
| "treat the user know nothing about the system / the bugs" | Explain the bug in plain words, define each domain term and column on first use, assume no knowledge of menus, branches or tables. |
| "mention which test case (e.g. staff id) to use and why" | In the overview table, name the exact test data of every case and the reason it was chosen (format in step 5). |
| "I have to check out to the checkpoint that hasn't fixed the issue yet" | Say whether seeing the bug on the old version is needed or optional. Give the old commit, and separate test data for it when the old version changes the data. |

## 1. Understand the change

- Read the diff (`git diff`, or the commit / branch given), the ticket or email, and the code around it.
  Use the conversation if the fix was just made there; do not investigate again.
- Write down: the symptom the user saw, the root cause in one plain sentence, what is fixed, and what else the
  change touches. Every affected field or path needs a test, not only the one that was reported.
- New feature: list each rule, branch, validation and permission. Each one needs at least one case.

## 2. Find the real UI path (do not guess)

Read the code until each step can be written with exact labels:

- Menu path: sitemap / router / nav config, including the roles that can see it.
- Page: search fields and their values, link and button text, required fields, defaults, confirm dialogs.
- When a button or link is hidden (status, year, permission), so "I can't see it" can be answered.
- Default values that make the test fail silently (e.g. a date range defaulting to last month). Call these out.
- **Side effects of each click**: email, SMS, notification, payment, batch job, sync. Check the flag or config for the
  exact test records. If something could reach a real person, warn before the step or choose another record.
- How to undo the step, and the nearby buttons that delete more than intended.

If a label or path cannot be confirmed, mark it 「未確認」.

## 3. Check the test data (read-only)

1. Find the connection the **test site** uses in the project config. Read it inside the script; never print passwords.
2. Confirm the database is DEV / SIT / UAT before connecting, and make the script stop if the name is not the expected
   one. Never production. If unsure, ask.
3. Run `SELECT` only, with the same joins and filters as the code. Return aggregates and the keys needed to find the
   records (record id, staff id). No names, phones, ID numbers or other personal data.
4. Decide for **each** changed field: would the old code and the new code give a different result with this data?
   If the result is the same, the data cannot prove the fix.
5. Say it clearly: 足夠 / 部分足夠 / 不足夠, with the numbers.
6. If not enough, choose the smallest data change that shows the difference. Prefer existing records that need one UI
   action. List the exact records, and calculate the expected result after the change.

If there is no database access, say so, give the query, and mark the numbers 「未查證」.

## 4. Check the fix yourself where possible

Run the real code path with fake data before and after the fix (unit test, small script, the real engine class).
State what this proves and what is still untested. Never describe something as tested if it was not run.

## 5. Write the document

Save as `test-cases.md` in the ticket folder (if there is none, ask or use the current folder; never inside the code
repo unless asked). Do not overwrite an existing one without reading it first. Use this structure:

1. **背景**: what the system / page / report is for, what the user saw, why it was wrong, what is fixed.
   No code in this part. Define domain terms here (what 「缺席」 means, what each column counts).
2. **測試前準備**: environment, URL, branch and whether it is committed / pushed / deployed, how to get the new version
   onto the test site, account or role needed, how to tell that the new version is live.
   Never write a password in the document; say where to get it.
3. **測試資料**: result of the data check, records to use, and how to create missing data click by click.
4. **測試案例總覽**: one row per case, with the test data to use and why, in the format below.
5. **測試案例**: one section per case, in the format below.
6. **還原**: how to put the test data back.
7. **疑難排解**: symptom → likely cause → what to do. Include "cannot see the menu / button", "result is still the old
   one" and "result is neither the old nor the new one".
8. **未測試 / 限制**: what is not covered and why.
9. **給開發人員**: files, commits, SQL used. Keep technical detail here, away from the steps.

### Format of the overview table

The staff ids below are made up; never copy real ones into this skill.

```markdown
| ID | 測試內容 | 類型 | 優先 | 測試資料 | 為甚麼用這項資料 | 修正前 | 修正後 |
|---|---|---|---|---|---|---|---|
| TC-01 | 侍產假附件太大，連續失敗 2 次 | Bug 重現 | 高 | 員工 900001 | 侍產假結餘是 0，沒有待審批或日後的假期，與用戶出事前相同 | -1，再到 -2 | 0 |
| TC-01（舊版本，可選） | 重現 bug | Bug 重現 | 低 | 員工 900002 | 舊版本會真的把結餘扣成負數，要用另一人，以免影響 900001 | -1，再到 -2 | - |
| TC-04 | 產假 98 日失敗 | Bug 重現 | 高 | 員工 900003 | 產假只限女性；這位在 DEV 申請過產假，而且結餘是 0 | -98 | 0 |
| TC-05 | 失敗後改用正確附件，成功提交 | 正常 | 高 | 員工 900001 | 必須是剛失敗過的同一人，才能證明失敗後仍可申請 | 無法提交 | 成功，+1 |
| TC-07 | 審批人拒絕 | Regression | 中 | 員工 900001 申請，900004 拒絕 | 900004 是 900001 的第一層審批人 | 0 | 0 |
```

- **測試資料**: the exact key the tester types or looks for: staff id, record id, report code, year, centre, file name.
  Use whatever fits the system. Never "any staff" or "a suitable record". Name every record or account a case needs.
- **為甚麼用這項資料**: the checked fact that makes it fit this case (balance is 0, no overlapping record, is the approver,
  same record as TC-05). Take it from the data check in step 3; mark it 「未查證」 if it was not checked.
- **修正前 / 修正後**: the short result of each version. Use the same value in both when nothing should change
  (regression). For a new feature, replace the two columns with one 「預期結果」 column.
- When running the old version changes the data, give that run its own row and its own test data, and say not to reuse it
  on the new version.
- Below the table, state: the order to run the cases and which ones depend on an earlier case, and backup test data for
  each kind of record (checked the same way).

### Format of a case

```markdown
### TC-01 總計列「缺席人數」等於各單位總和

- **目的**: 確認總計不再只顯示第一個單位的數字
- **類型**: Bug 重現 / 正常 / 邊界 / Regression / 權限
- **前置條件**: 已完成「測試資料」的第 1 至 2 項

| # | 操作 | 輸入 | 應該看到 |
|---|---|---|---|
| 1 | 在左邊選單按「A → B」 | - | 標題為「B」的頁面 |
| 2 | 在「年度」選擇 | `2026` | - |
| 3 | 按「搜尋」 | - | 出現 1 筆記錄 |

**預期結果**

| 檢查位置 | 修正前（錯誤） | 修正後（正確） | 怎樣計算 |
|---|---|---|---|
| 總計列 BU 欄 | 0 | 2 | 1 + 1 |

- **Pass**: 所有數字與「修正後」相同
- **Fail**: 任何一項不同；請截圖，並記下輸入的條件和時間
- **實際結果**: ______ ☐ Pass ☐ Fail
```

One action per row. Write the value to type, not "enter a suitable date". Say where on the screen or sheet to look.

### Cases to cover

- The exact scenario that was reported.
- Every other field or path with the same root cause.
- Things next to the change that must **not** change (regression), e.g. detail rows, other years, other report types.
- Boundaries: first / last day of a range, zero records, one record, empty or N/A values, division by zero.
- Filters and options used alone and together (one centre / all centres).
- Permission, if the change or the page depends on roles.
- New feature: invalid input and its error message, cancel / back, saving twice.

Leave out cases that do not apply, and do not pad. For a case that cannot be run with the current data, keep it, mark it
「需要額外資料」 and say which data.

## 6. Check before replying

- Read it as someone who has never opened the system. Any step that raises "where?", "which one?", "what value?" or
  "how do I know it worked?" must be rewritten.
- Every expected number is calculated or comes from a query, and shows how it was calculated.
- Each changed field has at least one case where old and new results differ.
- Labels match the source exactly.
- Every row of the overview names its test data and the reason, and they agree with the 前置條件 of that case.
- The environment in the document is the one whose data was checked.

In the reply give: link to the file, 足夠 / 不足夠, the case overview table, and any side effect or blocker
(e.g. branch not pushed). Offer to check the data again after the user has prepared it. Do not commit, push, deploy or
change data.

## Hints for the MsgBox repo (`mbx`)

- Old `.aspx` / `.cs` files are often Big5: read with `iconv -f BIG5-HKSCS -t UTF-8 -c`, otherwise labels are garbled.
- Menu titles and roles: `wcFramework/Web.sitemap` (`noshow="Y"` = not in the menu, reached from another page).
- `wcFramework/web.config` can have an XML namespace: select nodes with `local-name()`. The main site database is
  `SiteSqlServer`.
- XML reports: menu「報表資訊 → 所有報表」, registered in `COM_RPT` (`rpt_xml` → `rptCode` → `app_report/rptTemplate/`).
  Parameters, labels and defaults are in the `.config`; a `toDate` parameter gets one day added, so the end date is included.
  Click the report **name** to run it; 「內容」 opens its settings.
- `.config` / `.xml` template changes need no rebuild.
