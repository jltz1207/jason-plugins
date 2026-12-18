# skh-work

工作用 skills：開 log ticket、寫測試案例、root-cause 報告 email、release notes、解釋 SQL。

## 安裝

```
/plugin install skh-work --marketplace jltz1207/jason-plugins
```

## Skills

| Skill | 用法 | 說明 |
|---|---|---|
| init-log | `/skh-work:init-log <email 路徑> [project branch ...]` | 由用戶 email 開 ticket：在 `Jason-storage\Logs` 建資料夾並複製 email，詢問 project 與 branch，不切換 branch 讀 code 找 root cause，按固定範本寫 `README.md` |
| gen-test | `/skh-work:gen-test [ticket 資料夾、branch 或 commit] [重點]` | 產生 `test-cases.md`：給完全不認識系統的人看的逐步測試案例，包括測試資料是否足夠（唯讀 SQL）、修正前後的預期結果、還原和疑難排解 |
| email-report | `/skh-work:email-report [recipient] [extra instructions]` | Short English root-cause report email ("Dear Cody, After checking, I have found the cause. ...") |
| release-notes | `/skh-work:release-notes [change, SR / LOG no., background]` | One Traditional Chinese release-note line per change, e.g. `新增PE underspending 報表欄位 (SR0827)` |
| explain-sql | `/skh-work:explain-sql <file.sql> [步驟、行或 expression]` | 逐步解釋 SQL；需要時用假資料在 dev 實際執行（只用 temp table，不改資料），寫成 `demo/demo_fake_data.sql` 和 `demo/demo_explained.md` |
