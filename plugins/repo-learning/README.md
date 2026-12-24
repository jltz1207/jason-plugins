# repo-learning

用來理解陌生 repo 的工具。原則是**自己先猜、先做，Claude 只給 hint 和驗證**，不會一開始就丟出完整的摘要。

例外是 `craft-highlevel`：它直接寫出文件，當作學完之後留下來查閱的參考。

## 安裝

```
/plugin install repo-learning --marketplace jltz1207/jason-plugins
```

## Skills

建議依序使用：tour → trace → quiz，最後用 craft-highlevel 留下整理好的文件。

| Skill | 用法 | 說明 |
|---|---|---|
| repo-tour-guide | `/repo-learning:repo-tour-guide` | 分 7 個階段由外而內認識 repo：外圍檔案 → 目錄 → entry point → data model → hot files → dependency graph → 自己畫架構圖 |
| trace-one-flow | `/repo-learning:trace-one-flow [功能]` | 追一條完整流程（vertical slice）：先預測路徑，再逐步驗證，最後自己畫 sequence diagram 並和 Claude 的版本對照 |
| repo-quiz | `/repo-learning:repo-quiz [題數]` | 根據實際的 code 出題，每題附 `path:line` 佐證；答錯先給 hint，可重答一次 |
| craft-highlevel | `/repo-learning:craft-highlevel [repo 路徑] [範圍]` | 在 `docs/highlevel/` 產生流程圖文件：依功能分資料夾，每個重要 flow 一個檔案（使用者操作、背景工作、啟動、權限、失敗路徑），每個元件一個檔案（vector store、LLM provider、資料庫等，放在 `components/`），加上總覽和 README 索引；每張 mermaid 圖都對照 code 並實際 render 檢查，不會 commit |
