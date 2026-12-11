# journal

彙整某一天在所有 Claude Code session（CLI、desktop app、所有 project）做過的事。

## Skills

| Skill | 用途 |
|---|---|
| `/journal:daily-recap [YYYY-MM-DD]` | 預設昨天；讀取 `~/.claude/projects` 所有 transcript，依 project / 主題整理成果與待辦 |

## Script

`skills/daily-recap/scripts/collect_day.py [date] [--root DIR] [--max-chars N]`：只用 stdlib，輸出當天的 prompt 與 Claude 最終回覆，並去除 fork / continue session 的重複訊息。
