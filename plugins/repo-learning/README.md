# repo-learning

用來理解陌生 repo 的工具。原則是**自己先猜、先做，Claude 只給 hint 和驗證**，不會一開始就丟出完整的摘要。

## 安裝

```
/plugin install repo-learning --marketplace jltz1207/jason-plugins
```

## Skills

建議依序使用：tour → trace → quiz。

| Skill | 用法 | 說明 |
|---|---|---|
| repo-tour-guide | `/repo-learning:repo-tour-guide` | 分 7 個階段由外而內認識 repo：外圍檔案 → 目錄 → entry point → data model → hot files → dependency graph → 自己畫架構圖 |
| trace-one-flow | `/repo-learning:trace-one-flow [功能]` | 追一條完整流程（vertical slice）：先預測路徑，再逐步驗證，最後自己畫 sequence diagram 並和 Claude 的版本對照 |
| repo-quiz | `/repo-learning:repo-quiz [題數]` | 根據實際的 code 出題，每題附 `path:line` 佐證；答錯先給 hint，可重答一次 |
