# skh

工作用 skills：開 log ticket、寫測試案例、root-cause 報告 email、release notes、解釋 SQL、CSV 轉格式化 Excel。

## 安裝

```
/plugin install skh --marketplace jltz1207/jason-plugins
```

## Skills

| Skill | 用法 | 說明 |
|---|---|---|
| init-log | `/skh:init-log <email 路徑> [project branch ...]` | 由用戶 email 開 ticket：在 `Jason-storage\Logs` 建資料夾並複製 email，把 session 改名為 `#LOGIT<number> - <名稱>`，詢問 project 與 branch，不切換 branch 讀 code 找 root cause，按固定範本寫 `README.md` |
| gen-test | `/skh:gen-test [ticket 資料夾、branch 或 commit] [重點]` | 產生 `test-cases.md`：給完全不認識系統的人看的逐步測試案例，包括測試資料是否足夠（唯讀 SQL）、每個案例用哪項測試資料和原因、修正前後的預期結果、還原和疑難排解 |
| email-report | `/skh:email-report [recipient] [extra instructions]` | Short, one-paragraph English root-cause report email ("Dear Cody, After checking, I have found the cause. ...") |
| release-notes | `/skh:release-notes [change, SR / LOG no., background]` | One Traditional Chinese release-note line per change, e.g. `新增PE underspending 報表欄位 (SR0827)` |
| explain-sql | `/skh:explain-sql <file.sql> [步驟、行或 expression]` | 逐步解釋 SQL；需要時用假資料在 dev 實際執行（只用 temp table，不改資料），寫成 `demo/demo_fake_data.sql` 和 `demo/demo_explained.md` |
| format-csv | `/skh:format-csv <資料夾或 file.csv ...> [--out <path.xlsx>]` | 把資料夾內的 CSV（例如 SQL 查詢結果）合併成一個格式化的 `[FORMATTED] <name>.xlsx`：每個 CSV 一個 sheet、凍結首列、篩選、自動欄寬；分析後可標示問題列並加 Summary sheet |
