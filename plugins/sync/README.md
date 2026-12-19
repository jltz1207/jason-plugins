# sync

讓這台電腦上不同環境、不同帳號的 Claude Code session 都接得上。

- **sync-wsl**：在 WSL2 和 Windows 之間雙向同步 session transcript，兩邊的 `/resume` 都能列出所有 session。
- **sync-all-desk-session**：把同一個 Windows 使用者底下、其他 Claude 帳號的 desktop app（Code 分頁）session，帶到目前帳號的側欄。

## 安裝

```
/plugin install sync --marketplace jltz1207/jason-plugins
```

要在 WSL 和 Windows 兩邊都能執行 `sync-wsl`，兩邊的 Claude Code 都要安裝。

## Skills

| Skill | 指令 | 輸出 |
|---|---|---|
| sync-wsl | `/sync:sync-wsl [--apply] [--include-active]` | 先列出 dry-run 計畫，確認後雙向複製 session，回報複製、更新、conflict 的數量 |
| sync-all-desk-session | `/sync:sync-all-desk-session [--apply] [--update] [--undo]` | 先列出 dry-run 計畫，確認後把其他帳號的 session 複製到目前帳號，並寫一份可還原的 manifest |

## Session 的兩個部分

Desktop Code 分頁的 session 底層也是 Claude Code session，由兩部分組成：

- **Transcript**：`%USERPROFILE%\.claude\projects\…\<id>.jsonl`，CLI 和 desktop 共用同一個位置和格式。
- **Desktop metadata**：`%APPDATA%\Claude\claude-code-sessions\<帳號>\<org>\local_<id>.json`（舊版 app：`%LOCALAPPDATA%\Claude-Data\claude_*\claude-code-sessions\…`），只有 desktop app 使用，側欄靠它顯示。

## 各自同步什麼

| | `sync:sync-wsl` | `sync:sync-all-desk-session` |
|---|---|---|
| 同步方向 | WSL ↔ Windows | 其他 Claude 帳號 → 目前帳號（同一個 Windows 使用者） |
| Transcript（`.jsonl`） | ✅ 會同步，CLI 和 desktop 的 session 都包含 | ❌ 不需要，各帳號本來就共用 |
| Desktop metadata（`local_*.json`） | ❌ 不處理 | ✅ 只處理這個 |
| CLI session | ✅ 兩邊都能 `/resume` | ❌ 不相關（CLI 本來就看得到所有帳號的 transcript） |
| Desktop session | ⚠️ 只同步內容，不會出現在側欄（見下面說明） | ✅ 會出現在目前帳號的側欄 |

## sync-wsl

WSL 的 transcript 放在 `~/.claude/projects/-mnt-c-Users-me/`，Windows 的放在 `%USERPROFILE%\.claude\projects\C--Users-me\`。
這個 skill 會把每個 session 複製到另一邊，改寫裡面的 `cwd` 欄位（`/mnt/c/...` ↔ `C:\...`）。兩邊都有同一個 session 時，保留較長的那份。

- 同步 `projects/<dir>/<id>.jsonl` 和它的 `<id>/` 資料夾（subagent transcript、tool results）。
- 不同步：`memory/`、`file-history/`、`history.jsonl`、設定檔、desktop 側欄的 metadata。
- 它只認 `.claude\projects` 裡的 transcript，不分 CLI 還是 desktop，所以 desktop session 的對話內容也會被複製到 WSL。
- 複製到 WSL 的 session，只能在 WSL 用 CLI（`claude --resume`）接續。WSL 裡沒有 desktop app。
- 從 WSL 複製到 Windows 的 session，可以在 Windows CLI 用 `/resume` 接續。它會不會出現在 desktop 側欄就不確定了：desktop 有把 CLI transcript 收進側欄的機制（metadata 裡有 `"fromCliTranscript":true`），但什麼時候、在什麼條件下會收，**未實測，屬推論**。
- `cwd` 是 WSL 專屬路徑（`/`、`/home/...`）的 session，Windows 打不開，會跳過。
- 5 分鐘內有修改的 session 視為進行中，會跳過。
- 被覆寫的檔案備份到 `<target>/.claude/backups/session-sync/<timestamp>/`。

Script：`skills/sync-wsl/scripts/sync_sessions.py`（Python 3，只用 stdlib），用 `python3 sync_sessions.py --help` 查看參數。

## sync-all-desk-session

Desktop app 把側欄的 metadata 依帳號分開存放，transcript 則是所有帳號共用，所以只要複製 metadata 就夠了。

- 只複製 `local_*.json`；已刪除的 session 和封存索引（`archived-sessions.idx`）不複製。
- 前提是另一個帳號的 `local_*.json` 已經存在。從沒在 desktop 開過的純 CLI session 沒有 `local_*.json`，所以不會被處理。
- 在 `.claude\projects` 找不到 transcript 的 session 會跳過。
- 每次 `--apply` 都會寫一份 `%USERPROFILE%\.claude\backups\desk-session-sync\<timestamp>\manifest.json`，`--undo` 會還原最近一次的執行。
- 同步後要重新啟動 desktop app，側欄才會出現。
- 依賴 desktop app 沒有公開文件的資料夾結構，app 更新後可能失效。

Script：`skills/sync-all-desk-session/scripts/sync_desk_sessions.py`（Python 3，只用 stdlib），用 `python sync_desk_sessions.py --help` 查看參數。
