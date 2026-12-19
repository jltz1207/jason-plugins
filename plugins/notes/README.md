# notes

把錄音、影片轉成結構化的 Obsidian 學習筆記。

## 安裝

```
/plugin install notes --marketplace jltz1207/jason-plugins
```

## Skills

| Skill | 指令 | 輸出 |
|---|---|---|
| audio-to-notes | `/notes:audio-to-notes <audio-or-folder> [-o OUT_DIR] [--lang yue\|zh\|en] [--stage audio\|transcript\|note]` | 音檔 → faster-whisper 帶時間戳逐字稿 → 章節標題附開始時間的筆記（適合單一講者的課程 / 講座錄音） |
| video-to-notes | `/notes:video-to-notes <video-or-folder> [-o OUT_DIR] [--lang yue\|zh\|en] [--no-slides] [--stage audio\|slides\|transcript\|note]` | 影片 → 抽音訊、逐字稿、投影片 keyframe → 內嵌圖片與 mermaid 圖的筆記 |

- 需要 `ffmpeg` 與 Python 套件 `faster-whisper`（細節見各 skill 的 `references/pipeline.md`）。
- 可用 `--stage` 只跑 pipeline 其中一段（例如只要逐字稿）。
