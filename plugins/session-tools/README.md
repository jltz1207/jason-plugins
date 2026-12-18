# session-tools

Session 相關 skills：handoff 交接文件、每日 session 日誌。

## 安裝

```
/plugin install session-tools --marketplace jltz1207/jason-plugins
```

## Skills

| Skill | 用法 | 說明 | 來源 |
|---|---|---|---|
| handoff | `/session-tools:handoff [下個 session 的用途]` | 把目前對話整理成 handoff 文件（存在 OS temp 目錄），給新的 agent 接手 | 外部 skill，原樣複製自 `~/.claude/skills/handoff`；來源：[mattpocock/skills](https://github.com/mattpocock/skills)（`skills/productivity/handoff`） |
| log-sessions | `/session-tools:log-sessions [--days N] [--log-dir DIR]` | 掃描所有 Claude Code session transcript，每天一個日誌檔，存在 `Jason-storage/session-logs/<電腦名稱>/`（例如 `MYPC01/20261212.md`），沒有 session 的日子不建檔。按專案分組（規則在各電腦自己的 `session-logs/<電腦名稱>/projects.json`），每個 session 記錄路徑、branch、時間、Ticket、做了什麼、結果、待辦；btw 和 fork 併入主 session。第一次補最近 7 天，之後補上次到今天的空檔；今天的檔名加 `x`（`20261218x.md`），下次執行時更新 | 自己寫的 |
