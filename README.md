# jason-plugins

Jason 個人的 Claude Code plugin marketplace，用來在各裝置同步 skills。

## 加入 marketplace

```
/plugin marketplace add jltz1207/jason-plugins
```

## Plugins

| Plugin | Skills | 說明 |
|---|---|---|
| [skh-work](plugins/skh-work) | `init-log`、`gen-test`、`email-report`、`release-notes`、`explain-sql` | 工作用：由 email 開 log ticket、寫測試案例、root-cause 報告 email、繁中 release notes、用假資料逐步解釋 SQL |
| [repo-learning](plugins/repo-learning) | `repo-tour-guide`、`trace-one-flow`、`repo-quiz` | Socratic 方式學習陌生 repo：由外而內導覽、追蹤一條 flow、按 code 出題測驗 |
| [markdown-tools](plugins/markdown-tools) | `md-to-html` | 把 Markdown 筆記轉成獨立 HTML（mermaid、callout、目錄） |
| [sync](plugins/sync) | `sync-wsl`、`sync-all-desk-session` | 同步 WSL 與 Windows 的 session，以及把其他帳號的 desktop app session 複製到目前帳號 |

## 安裝

```
/plugin install <plugin> --marketplace jltz1207/jason-plugins
```
