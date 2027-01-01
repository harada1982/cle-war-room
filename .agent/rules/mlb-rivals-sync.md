---
trigger: always_on
description: MLB 9局職棒勁旅對決26 CLE 戰情室 Google Docs / Google Sheets 雲端單一真相來源與雙向自動同步永久規則
---

# MLB Rivals CLE 戰情室｜雲端單一真相來源與雙向自動同步規則

本規則為本專案（`cle-war-room`）永久有效之工作協議，凡於本專案啟動任何分析、資料更新、戰情頁建置或規則修訂任務皆須嚴格遵守。

---

## 1. 雲端單一真相來源（Single Source of Truth）

一律透過內建 Google Docs（`gdocs`）、Google Sheets（`gsheets`）與 Google Drive（`gdrive`）外掛 CLI 直接讀寫下列兩份雲端檔案，**嚴禁建立重複檔案或副本**：

1. **動態規則書（Google Docs：`Meta_Brain.md`）**
   - Document ID：`19TQpZkcSw72vdeVZx9Wb71S72lB4j7ozIkQ7htrxTqA`
   - URL：https://docs.google.com/document/d/19TQpZkcSw72vdeVZx9Wb71S72lB4j7ozIkQ7htrxTqA/edit
   - 預設分頁：`t.0`（`Tab 1`）

2. **結構化資料庫（Google Sheets：`MLB_Rivals_CLE_DataHub`）**
   - Spreadsheet ID：`1YqNBr_XkOZhi1-RoB3r22FqTk3Cu4M67gwSTYkOfLXg`
   - URL：https://docs.google.com/spreadsheets/d/1YqNBr_XkOZhi1-RoB3r22FqTk3Cu4M67gwSTYkOfLXg/edit
   - 分頁與必保留公式結構：
     - `Season_Log`（Sheet ID `0`）：欄 `A:L`。**`I` 欄（勝率）每筆資料列含公式 `=G{row}/(G{row}+H{row})`**，寫入或新增列時必須保留／延續該公式，不得以純數值覆蓋。
     - `Batters`（Sheet ID `1`）：欄 `A:L`；第 `2:10` 列為先發 1–9 棒、第 `11` 列為板凳。**第 `12` 列（`先發平均/合計`）`D12:I12` 含 `=AVERAGE(D2:D10)`、`=AVERAGE(E2:E10)`、`=SUM(F2:F10)`～`=SUM(I2:I10)`，嚴禁覆寫。**
     - `Pitchers`（Sheet ID `2`）：欄 `A:O`；第 `2:13` 列為 12 名投手。**第 `14` 列（`團隊合計`）`F14:I14` 含 `=SUM(F2:F13)`～`=SUM(I2:I13)`，嚴禁覆寫。**
     - `Inventory`（Sheet ID `3`）：欄 `A:E`（類別／項目名稱／數量／更新日期／備註與用途），原地更新既有項目列，不重複新增同名項目。

---

## 2. 雙向自動同步協議

### A. 【開始任務前】雲端拉取與本地對齊（Pre-Task Sync）

1. **檢查連線並讀取最新雲端版本**：
   ```bash
   gdocs readonly read 19TQpZkcSw72vdeVZx9Wb71S72lB4j7ozIkQ7htrxTqA
   gsheets readonly read-all 1YqNBr_XkOZhi1-RoB3r22FqTk3Cu4M67gwSTYkOfLXg --json
   ```
2. **時間戳與欄位級衝突防呆**：
   - 先比對雲端與本地 `cle_state.json` 各區塊（`meta.version`、`meta.updatedAt`、最新賽季與場數、打者／投手數據、潛力核對、庫存餘額）之最新時間戳。
   - 若雲端資料較新（例如 Gemini 端剛更新過戰績、庫存、潛力或規則），立即將較新內容同步寫入本地 `cle_state.json`。
   - 若本地 `cle_state.json` 的特定區塊時間戳**晚於**雲端，**嚴禁以較舊雲端資料覆寫較新本地資料**；須保留較新數據、於回覆中明確標註版本落差，並依任務需求或使用者確認將較新本地數據回寫雲端。
3. **同步重建本地戰情 HTML**：
   - 凡 `cle_state.json` 有任何變動，務必執行：
     ```bash
     python3 build_pages.py
     ```
     以同步更新 `docs/index.html` 與 `docs/data/cle_state.json`；若專案或工作區存在獨立 `cle_war_room.html`，亦同步執行：
     ```bash
     python3 analyze.py sync <cle_war_room.html路徑>
     ```

### B. 【完成分析或修改後】原地寫回雲端（Post-Task Write-Back）

凡使用者於本專案上傳新戰績、修改潛力／庫存，或更新戰術／認知規則，於更新本地 `cle_state.json` 與戰情頁 HTML 後，**必須直接原地寫回上述 Google Docs 與 Google Sheets**，確保 Gemini 端即時讀到最新版：

1. **Google Sheets 原地寫回規範**：
   - 寫入前先以 `--value-render-option FORMULA` 檢查目標區間，確認所有公式列位置。
   - 僅寫入最小必要範圍（narrowest range），避免整頁覆寫破壞格式與公式：
     - `Season_Log`：新增賽季節點列時，寫入 `A:H` 與 `J:L`，並在 `I` 欄寫入對應 `=G{row}/(G{row}+H{row})` 公式（或先以 `mutate write` 寫入含公式列並確認運算正確）。
     - `Batters`：僅更新資料列（`A2:L11`），必要時更新標頭欄名（如 `D1` 場數標註），**絕不動第 12 列公式**。
     - `Pitchers`：僅更新資料列（`A2:O13`），必要時更新標頭欄名（如 `D1` 場數標註），**絕不動第 14 列公式**。
     - `Inventory`：原地更新對應項目之數量、更新日期與備註；同時更新最末列 `Meta_Brain.md` 版本號與日期。
   - 嚴禁使用 `mutate create`、`mutate clear`、`mutate delete-sheet` 等破壞性或建立重複檔案之指令。

2. **Google Docs 原地寫回規範**：
   - 僅原地修改 `19TQpZkcSw72vdeVZx9Wb71S72lB4j7ozIkQ7htrxTqA`，**嚴禁 `mutate create` 或 `import-md` 建立新檔**。
   - 修改前先以 `gdocs readonly list-comments` 確認有無未解決留言；一律採用非破壞性局部原地更新（`gdocs mutate sed`、`gdocs mutate update-table`、`gdocs mutate batch` 搭配 `--after`/`--before`）。
   - 每次規則或認知修訂須同步更新：
     - 檔頭版本號（`目前版本`）、最後更新日期與隊伍現況摘要；
     - 「第一章 認知修正日誌」（寫明日期、變更項目、舊認知 → 新認知 → 證據來源）；
     - 對應章節（如第五章隊伍現況／養成進度、第八章 CLE 專屬權重表）。

---

## 3. 專案必守連動防呆（摘要）

- **跨遊戲防汙染**：嚴禁混入《MLB 9局職棒 26》技能或門檻術語（精準、最強、預知、超打、白教、80/85/90/160 等）。
- **資源與光環紅線**：遵守 `cle_state.json` 的 `redLines` 與 `analyze.py` 檢查（過渡卡禁投高階資源、Robin Roberts 唯一「投手化學效應」光環鎖定、高級潛力重設券與訓練重新分配券保留規範）。
