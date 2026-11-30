# markdown-tools

處理 Markdown 筆記的工具。

## 安裝

```
/plugin install markdown-tools --marketplace jltz1207/jason-plugins
```

## Skills

| Skill | 指令 | 輸出 |
|---|---|---|
| md-to-html | `/markdown-tools:md-to-html <file.md 或 folder> [--out <dir>] [--open] [--no-toc]` | 單檔 HTML：mermaid 圖、Obsidian callout、程式碼上色、目錄、淺色 / 深色主題 |

- 只用 Python 標準函式庫，不用 `pip install`。
- 頁面在瀏覽器裡用 `marked`、`mermaid`、`highlight.js` render（固定版本的 CDN），第一次開啟需要連網。
- folder 模式會遞迴轉換所有 `*.md`，相對 `.md` link 會改成 `.html`。
