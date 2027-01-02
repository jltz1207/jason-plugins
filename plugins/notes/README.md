# notes

把錄音、影片轉成結構化的 Obsidian 學習筆記；把對話中學到的內容寫進 notes vault；每週出題幫助記住筆記。

## 安裝

```
/plugin install notes --marketplace jltz1207/jason-plugins
```

## Skills

| Skill | 指令 | 輸出 |
|---|---|---|
| audio-to-notes | `/notes:audio-to-notes <audio-or-folder> [-o OUT_DIR] [--lang yue\|zh\|en] [--stage audio\|transcript\|note]` | 音檔 → faster-whisper 帶時間戳逐字稿 → 章節標題附開始時間的筆記（適合單一講者的課程 / 講座錄音） |
| video-to-notes | `/notes:video-to-notes <video-or-folder> [-o OUT_DIR] [--lang yue\|zh\|en] [--no-slides] [--stage audio\|slides\|transcript\|note]` | 影片 → 抽音訊、逐字稿、投影片 keyframe → 內嵌圖片與 mermaid 圖的筆記 |

| mark-notes | `/notes:mark-notes [主題文字 \| 貼上的片段 \| 檔案路徑]` | 把內容加進 notes vault（`~/Documents/Jason-storage/notes`）：先訪談確認要加什麼、加在哪個檔案的哪一節或新建哪個檔，依 vault 的 `CLAUDE.md` 寫入、實跑 demo、更新 README index，最後只 commit 這次改動的檔案（不 push） |
| recall | `/notes:recall [publish \| all \| stats \| topics]` | 每期約 20 題開放題，只考基本概念（X 是什麼、X 和 Y 的差別），細節留在筆記裡查；寫到 vault 的 `_review/weekly/<日期>.md` 和 `.html`（答案摺疊；HTML 有作答框）；每期 14 題新題、6 題複習，另加上次不熟的（最多 10 題）；每題按「想得起來」（30、90、180 天後再出現）或「先看了答案」（7 天後再出現），沒按的下期先出；每次執行都更新 `_review/all/all-question-<日期>.md` 和 `.html`，把全部題目分成新題、複習、已完成，在網頁按按鈕同樣會記錄；出刊前先和最新的筆記對照，未核對的題目不出；`_review/topics.md` 勾選要出題的主題；`_review/months/` 按筆記的 `created` 月份列出題目和進度，每月最多 15 題 |

- audio-to-notes、video-to-notes 需要 `ffmpeg` 與 Python 套件 `faster-whisper`（細節見各 skill 的 `references/pipeline.md`）。
- mark-notes 沒給參數時，會從目前對話列出候選主題讓你選。
- recall 第一次用時選 2–3 個主題資料夾；`publish` 只出刊不提問，給排程用。按鈕要用本機 server 開啟（`/notes:recall` 或雙擊 vault 的 `_review/open.cmd`）。進度存在 vault 的 `_review/questions.json`，打的答案自動存到 `_review/answers.json`（同一題再出現時可對照上次的答案），不會自動 commit。只需要 Python 3.9+。
- 可用 `--stage` 只跑 pipeline 其中一段（例如只要逐字稿）。
