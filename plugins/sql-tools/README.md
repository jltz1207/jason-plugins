# sql-tools

理解和解釋 SQL script 的工具。

## 安裝

```
/plugin install sql-tools --marketplace jltz1207/jason-plugins
```

## Skills

| Skill | 指令 | 輸出 |
|---|---|---|
| explain-sql | `/sql-tools:explain-sql <file.sql> [步驟、行或 expression]` | 逐步解釋 SQL；需要時用假資料在 dev 實際執行，寫成 `demo/demo_fake_data.sql` 和 `demo/demo_explained.md` |

- 只在 dev database 執行，真實 table 全部換成 temp table，不會改資料。
- 假資料用 `D01` 這類虛構 ID；文件中的數字全部來自實際執行，未執行的標「示意」。
- 執行 SQL 用專案現有的方法；沒有的話會先問。
