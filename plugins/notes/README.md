# notes

把錄音、影片轉成結構化的 Obsidian 學習筆記；把對話中學到的內容寫進 notes vault。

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

- audio-to-notes、video-to-notes 需要 `ffmpeg` 與 Python 套件 `faster-whisper`（細節見各 skill 的 `references/pipeline.md`）。
- mark-notes 沒給參數時，會從目前對話列出候選主題讓你選。
- 可用 `--stage` 只跑 pipeline 其中一段（例如只要逐字稿）。
