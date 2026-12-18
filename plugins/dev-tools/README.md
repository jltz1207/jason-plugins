# dev-tools

處理 support ticket、修正 bug 或開發新功能時用的工具。

## 安裝

```
/plugin install dev-tools --marketplace jltz1207/jason-plugins
```

## Skills

| Skill | 用法 | 說明 |
|---|---|---|
| init-log | `/dev-tools:init-log <email 路徑> [project branch ...]` | 由用戶 email 開 ticket：在 `Jason-storage\Logs` 建資料夾並複製 email，詢問 project 與 branch，不切換 branch 讀 code 找 root cause，按固定範本寫 `README.md` |
| gen-test | `/dev-tools:gen-test [ticket 資料夾、branch 或 commit] [重點]` | 產生 `test-cases.md`：給完全不認識系統的人看的逐步測試案例，包括測試資料是否足夠（唯讀 SQL）、修正前後的預期結果、還原和疑難排解 |
