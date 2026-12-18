---
name: format-csv
description: Merge the CSV files of a folder (e.g. SQL query results in sql-request/result) into one formatted Excel workbook named "[FORMATTED] <name>.xlsx" — one sheet per CSV, styled header, frozen first row, filters, auto column width, real dates and numbers — then, when the issue has been analysed, highlight the problem rows, add notes and a Summary sheet. Use when the user runs /format-csv or asks to format / tidy / merge CSV results into Excel.
argument-hint: "<folder | file.csv ...> [--out <path.xlsx>]"
---

# format-csv

把一個資料夾（或多個）的 CSV 合併成一個格式化的 `.xlsx`。輸出檔名**一定**以 `[FORMATTED] ` 開頭。原 CSV 不改動。

## Steps

1. 決定輸入：參數給的資料夾或 CSV；沒有就用目前對話中剛提到的 result 資料夾（例如 `sql-request/result`），不確定就問。
2. 執行 bundled script（openpyxl、pandas 已安裝）：

   ```bash
   python -I "${CLAUDE_PLUGIN_ROOT}/skills/format-csv/scripts/format_csv.py" "<folder or csv files>" [--out "<path.xlsx>"]
   ```

   - 預設輸出：`<folder>/[FORMATTED] <CSV 共同前綴>.xlsx`；`--out` 沒有前綴會自動加上。
   - 已是 `[FORMATTED] ` 開頭的檔不會被當成輸入。
   - script 做的事：
     - 每個 CSV 一個 sheet，sheet 名 = 檔名去掉共同前綴（例如 `result1`），最多 31 字元。
     - 編碼依序試 `utf-8-sig` → `cp950` → `cp1252`。
     - `NULL` / 空字串 → 空格。
     - `yyyy-mm-dd[ hh:mm:ss.fff]` → 真日期；午夜的只顯示日期。
     - 整數、小數 → 數字，小數位數跟原 CSV 一樣。
     - 有前導零的值（例如 staff id `017263`）保留為文字。
     - 字型 Arial；header 深藍底白字，凍結首行，有 auto filter，欄寬自動（上限 60），長文字自動換行。
   - script 印出 JSON：輸出路徑、每個 sheet 對應的 CSV、行數與欄數。
3. **如果對話中已經分析過這批資料**（例如已找到 root cause），用 openpyxl 在同一個檔案上加：
   - 一個 `Summary` sheet，放第一個：
     - 關鍵數字用**公式**從資料 sheet 算（`SUMIFS` / `INDEX` / `MATCH`），不要寫死。
     - 下方寫 root cause 和顏色說明。
   - 有問題的行標顏色：紅 `F8CBAD` = 直接出錯的行；黃 `FFF2CC` = 相關或有風險的行。
   - 在最右邊加一欄 `Note`，用紅色斜體寫明原因。
   - 為 code 值加一欄可讀名稱（例如 status code → `Approved` / `Cancel`、txn type → `Apply` / `Cancel`），常數從 repo 查。
   - sheet 改用有意義的名稱（例如 `Balance`、`LeaveDetail`、`Breakdown`、`BalTxn`）。改名後要更新公式裡的 sheet 參照。
   - 沒有分析過就只做第 2 步，不要自己猜哪些行有問題。
4. 有公式就要重算並核對：
   - Windows 上 xlsx skill 的 LibreOffice `recalc.py` 會失敗（`socket` 沒有 `AF_UNIX`）。改用本機 Excel COM（PowerShell）：

     ```powershell
     $p = (Resolve-Path "<path.xlsx>").Path
     $xl = New-Object -ComObject Excel.Application; $xl.DisplayAlerts = $false
     $wb = $xl.Workbooks.Open($p); $xl.CalculateFull()
     $ws = $wb.Sheets.Item("Summary"); 1..15 | % { "{0} | {1}" -f $ws.Cells.Item($_,1).Text, $ws.Cells.Item($_,2).Text }
     $wb.Save(); $wb.Close(); $xl.Quit(); [void][Runtime.InteropServices.Marshal]::ReleaseComObject($xl)
     ```

   - 確認沒有 `#VALUE!` / `#NAME?` / `#REF!`，而且數字和分析一致。
5. 回覆：輸出檔的 markdown link、每個 sheet 的內容（table），以及標色的意思。
