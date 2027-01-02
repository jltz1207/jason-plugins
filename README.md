# jason-plugins

Jason 個人的 Claude Code plugin marketplace，用來在各裝置同步 skills。

## 加入 marketplace

```
/plugin marketplace add jltz1207/jason-plugins
```

## Plugins

| Plugin | Skills | 說明 |
|---|---|---|
| [skh](plugins/skh) | `init-log`、`gen-test`、`email-report`、`release-notes`、`explain-sql`、`format-csv` | 工作用：由 email 開 log ticket、寫測試案例、root-cause 報告 email、繁中 release notes、用假資料逐步解釋 SQL、CSV 合併成格式化 Excel |
| [repo-learning](plugins/repo-learning) | `repo-tour-guide`、`trace-one-flow`、`repo-quiz`、`craft-highlevel` | Socratic 方式學習陌生 repo：由外而內導覽、追蹤一條 flow、按 code 出題測驗；產生每個 flow、每個元件一個檔案的流程圖文件 |
| [notes](plugins/notes) | `audio-to-notes`、`video-to-notes`、`mark-notes`、`recall` | 把錄音、影片轉成帶時間戳逐字稿的 Obsidian 學習筆記（影片另含投影片截圖與 mermaid 圖）；訪談確認位置後，把對話中學到的內容寫進 notes vault；每週出題考 vault 裡的筆記，按間隔重複安排複習 |
| [markdown-tools](plugins/markdown-tools) | `md-to-html` | 把 Markdown 筆記轉成獨立 HTML（mermaid、callout、目錄） |
| [sync](plugins/sync) | `sync-wsl`、`sync-all-desk-session` | 同步 WSL 與 Windows 的 session，以及把其他帳號的 desktop app session 複製到目前帳號 |
| [dev-tools](plugins/dev-tools) | `codebase-review` | 審查整個 codebase 的架構、工程健康度與風險 |
| [session-tools](plugins/session-tools) | `handoff`、`log-sessions` | 把目前對話整理成 handoff 文件給下一個 agent；把每天的 Claude Code session 記錄成日誌檔 |

## 外部來源的 skills

以下 skills 不是自己寫的，原樣複製進來：

| Skill | Plugin | 來源 |
|---|---|---|
| codebase-review | dev-tools | [hoangnguyen0403/agent-skills-standard](https://github.com/hoangnguyen0403/agent-skills-standard) |
| handoff | session-tools | [mattpocock/skills](https://github.com/mattpocock/skills)（`skills/productivity/handoff`） |

## 安裝

```
/plugin install <plugin> --marketplace jltz1207/jason-plugins
```
